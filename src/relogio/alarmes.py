#!/usr/bin/env python3
"""Alarmes do Relógio: serviço pequeno da sessão (systemd --user, macbook-relogio-alarmes.service).

Dorme até o próximo alarme (no máximo 60 s, para acompanhar mudanças de relógio) e acorda também quando os
arquivos do Relógio mudam. Na hora, manda uma notificação (org.freedesktop.Notifications) com "Adiar" (9 min)
e "Parar" e toca o som do alarme em repetição pelo player do sistema, até alguém parar (no máximo 5 min).
Também toca o fim do Timer quando o app está fechado. Só QtCore e QtDBus: sem janelas, quase nada de CPU.
Uso: macbook-relogio-alarmes [--uma-vez]
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (AQUI, '/usr/local/share/pomar/relogio'):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import relogio_dados as D             # noqa: E402

from PyQt5.QtCore import QCoreApplication, QFileSystemWatcher, QMetaType, QObject, QProcess, QTimer, pyqtSlot  # noqa
from PyQt5.QtDBus import QDBusArgument, QDBusConnection, QDBusInterface, QDBusMessage  # noqa: E402

__version__ = '1.0.0'


def lista_texto(itens):
    """Lista de textos como 'as' no D-Bus (uma lista Python simples vira 'av' e o Notify recusa)."""
    arg = QDBusArgument()
    arg.add(list(itens), QMetaType.QStringList)
    return arg


SERVICO = 'org.freedesktop.Notifications'
CAMINHO = '/org/freedesktop/Notifications'


class Toque(QObject):
    """Um som em repetição, até parar() ou o tempo máximo."""

    def __init__(self, arquivo, maximo=D.TOQUE_MAX, pai=None):
        super().__init__(pai)
        self.cmd = D.comando_tocar(arquivo)
        self.proc = None
        self.ativo = True
        self.fim = QTimer(self, singleShot=True)
        self.fim.timeout.connect(self.parar)
        self.fim.start(maximo * 1000)

    def iniciar(self):
        if not self.cmd or not self.ativo:
            return
        self.proc = QProcess(self)
        self.proc.finished.connect(lambda *_: QTimer.singleShot(600, self.iniciar) if self.ativo else None)
        self.proc.start(self.cmd[0], self.cmd[1:])

    def parar(self):
        self.ativo = False
        self.fim.stop()
        if self.proc and self.proc.state() != QProcess.NotRunning:
            self.proc.kill()


class Alarmes(QObject):
    def __init__(self, barramento=None, agora=None):
        super().__init__()
        self.bus = barramento or QDBusConnection.sessionBus()
        self.abertas = {}                  # id da notificação → (alarme, toque)
        self.ag = D.Agendador(self.tocar, agora)
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.verificar)
        self.vigia = QFileSystemWatcher([D.dir_dados()], self)
        self.vigia.directoryChanged.connect(lambda *_: self.timer.start(300))
        self.bus.connect(SERVICO, CAMINHO, SERVICO, 'ActionInvoked', self.acao)
        self.bus.connect(SERVICO, CAMINHO, SERVICO, 'NotificationClosed', self.fechou)

    def verificar(self):
        try:
            seg = self.ag.verificar()
        except Exception as e:                  # arquivo em uso, disco cheio...: tenta de novo daqui a pouco
            print('alarmes:', e, file=sys.stderr)
            seg = 30
        self.timer.start(seg * 1000)
        return seg

    def tocar(self, a, tipo):
        toque = Toque(D.arquivo_som(a.get('som') or D.som_padrao()), pai=self)
        toque.iniciar()
        if tipo == 'timer':
            titulo, corpo, acoes = 'Timer', a.get('rotulo') or 'O timer terminou.', ['parar', 'Parar']
            if titulo == corpo:
                corpo = 'O timer terminou.'
        else:
            titulo = a.get('rotulo') or 'Alarme'
            corpo = f"{a['hora']:02d}:{a['minuto']:02d}"
            acoes = (['adiar', 'Adiar'] if a.get('adiar', True) else []) + ['parar', 'Parar']
        rid = QDBusArgument()
        rid.add(0, QMetaType.UInt)
        dicas = {'desktop-entry': 'macbook-relogio', 'category': 'alarm', 'urgency': QDBusArgumentByte(2),
                 'resident': True}
        i = QDBusInterface(SERVICO, CAMINHO, SERVICO, self.bus)
        r = i.call('Notify', 'Relógio', rid, 'chronometer', titulo, corpo, lista_texto(acoes), dicas, 0)
        if r.type() == QDBusMessage.ReplyMessage and r.arguments():
            self.abertas[int(r.arguments()[0])] = (a, toque)
        else:
            print('alarmes: Notify falhou:', r.errorMessage(), file=sys.stderr)

    @pyqtSlot(QDBusMessage)
    def acao(self, msg):
        a = msg.arguments()
        if len(a) < 2:
            return
        nid, acao = int(a[0]), str(a[1])
        if nid not in self.abertas:
            return
        alarme, toque = self.abertas.pop(nid)
        toque.parar()
        if acao == 'adiar' and alarme.get('id') not in (None, 'timer'):
            D.adiar(alarme['id'])
        elif acao == 'default':
            QProcess.startDetached('macbook-relogio', ['--alarmes'])
        i = QDBusInterface(SERVICO, CAMINHO, SERVICO, self.bus)
        arg = QDBusArgument()
        arg.add(nid, QMetaType.UInt)
        i.call('CloseNotification', arg)
        self.timer.start(300)

    @pyqtSlot(QDBusMessage)
    def fechou(self, msg):
        a = msg.arguments()
        if a and int(a[0]) in self.abertas:
            self.abertas.pop(int(a[0]))[1].parar()


def QDBusArgumentByte(v):
    arg = QDBusArgument()
    arg.add(v, QMetaType.UChar)
    return arg


def main():
    if '--version' in sys.argv:
        print(f'macbook-relogio-alarmes {__version__}')
        return
    app = QCoreApplication(sys.argv)
    av = Alarmes()
    if '--uma-vez' in sys.argv:
        av.ag.verificar()
        return
    QTimer.singleShot(0, av.verificar)
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
