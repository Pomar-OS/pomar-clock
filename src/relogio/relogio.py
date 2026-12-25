#!/usr/bin/env python3
"""Relógio: o app Relógio do macOS (Ventura em diante), com Relógio Mundial, Alarmes, Cronômetro e Timer.

- Relógio Mundial (⌘1): cartões com mostrador analógico (claro de dia, escuro à noite), cidade e diferença de
  horário; + busca cidades em português na base de fusos. A lista é a mesma do widget da Central de Notificações.
- Alarmes (⌘2): lista com chaves, repetição por dia da semana, rótulo, som e adiar; quem toca é o serviço
  macbook-relogio-alarmes (systemd --user), então o alarme toca com o app fechado.
- Cronômetro (⌘3): dígitos grandes ou mostrador analógico (⇧⌘A), voltas com a melhor em verde e a pior em vermelho.
- Timer (⌘4): horas/minutos/segundos ou atalhos prontos, anel que esvazia, hora de término e som no fim.
Claro/escuro seguem ~/.config/macbook-aparencia. Os dados ficam em relogio_dados.py.
"""
import math
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (AQUI, '/usr/local/share/pomar/relogio', os.path.join(AQUI, '..', 'comum')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import relogio_dados as D             # noqa: E402

try:
    import macmenu
except ImportError:
    macmenu = None

from PyQt5.QtCore import (QEvent, QFileSystemWatcher, QPointF, QProcess, QRectF, QSize, QTime, QTimer, Qt,  # noqa
                          pyqtSignal)
from PyQt5.QtGui import QColor, QFont, QFontMetricsF, QIcon, QKeySequence, QPainter, QPainterPath, QPalette, QPen  # noqa
from PyQt5.QtWidgets import (QAction, QActionGroup, QApplication, QCheckBox, QComboBox, QDialog, QHBoxLayout,  # noqa
                             QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QPushButton,
                             QScrollArea, QSpinBox, QStackedWidget, QTimeEdit, QVBoxLayout, QWidget)

__version__ = '1.0.0'
NOME = 'Relógio'
LARANJA = QColor('#ff9f0a')
VERDE = QColor('#30d158')
VERMELHO = QColor('#ff453a')
CFG_DIR = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
APARENCIA = os.path.join(CFG_DIR, 'macbook-aparencia')
ABAS = [('mundial', 'Relógio Mundial', 'Ctrl+1'), ('alarmes', 'Alarmes', 'Ctrl+2'),
        ('cronometro', 'Cronômetro', 'Ctrl+3'), ('timer', 'Timer', 'Ctrl+4')]
PRESETS = [(60, '1 min'), (180, '3 min'), (300, '5 min'), (600, '10 min'), (900, '15 min'), (1800, '30 min'),
           (3600, '1 h')]


# ---------------------------------------------------------------- aparência
def tema_escuro():
    v = os.environ.get('MACBOOK_APARENCIA', '').strip()
    if v in ('claro', 'escuro'):
        return v == 'escuro'
    try:
        with open(APARENCIA) as f:
            return f.read().strip() == 'escuro'
    except OSError:
        app = QApplication.instance()
        return bool(app) and app.palette().color(QPalette.Window).lightness() < 128


class Cores:
    def __init__(self, escuro):
        self.escuro = escuro
        if escuro:
            self.fundo, self.texto, self.sub = QColor('#1e1e1e'), QColor('#ffffff'), QColor('#98989d')
            self.cartao, self.linha, self.barra = QColor('#2a2a2c'), QColor(255, 255, 255, 26), QColor('#2b2b2d')
            self.botao, self.trilho = QColor('#3a3a3c'), QColor('#48484a')
        else:
            self.fundo, self.texto, self.sub = QColor('#ffffff'), QColor('#1c1c1e'), QColor('#86868b')
            self.cartao, self.linha, self.barra = QColor('#f2f2f4'), QColor(0, 0, 0, 22), QColor('#ececee')
            self.botao, self.trilho = QColor('#e5e5ea'), QColor('#d1d1d6')


def paleta(escuro):
    c = Cores(escuro)
    p = QPalette()
    for papel, cor in ((QPalette.Window, c.fundo), (QPalette.WindowText, c.texto), (QPalette.Text, c.texto),
                       (QPalette.Base, QColor('#2a2a2c') if escuro else QColor('#ffffff')),
                       (QPalette.AlternateBase, c.cartao), (QPalette.Button, c.botao), (QPalette.ButtonText, c.texto),
                       (QPalette.Highlight, QColor('#0a84ff')), (QPalette.HighlightedText, QColor('#ffffff')),
                       (QPalette.ToolTipBase, c.cartao), (QPalette.ToolTipText, c.texto),
                       (QPalette.PlaceholderText, c.sub)):
        p.setColor(papel, cor)
    p.setColor(QPalette.Disabled, QPalette.Text, c.sub)
    p.setColor(QPalette.Disabled, QPalette.WindowText, c.sub)
    return p


def _seta(cor):
    """Setinha ▾ das caixas de seleção, desenhada num SVG pequeno (o Qt não desenha triângulo só com CSS)."""
    import tempfile
    caminho = os.path.join(tempfile.gettempdir(), f'pomar-seta-{os.getuid()}-{cor.strip("#")}.svg')
    if not os.path.isfile(caminho):
        try:
            with open(caminho, 'w') as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="12" viewBox="0 0 10 12">'
                        f'<path d="M2 4.5 L5 1.5 L8 4.5 M2 7.5 L5 10.5 L8 7.5" fill="none" stroke="{cor}" '
                        'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')
        except OSError:
            return ''
    return caminho


def css_formularios(escuro, destaque='#0a84ff'):
    """Folhas, campos, listas e botões dos diálogos no estilo do macOS (o Qt puro parece Linux)."""
    fundo, campo, borda = ('#2c2c2e', '#3a3a3c', 'rgba(255,255,255,0.10)') if escuro else \
        ('#f5f5f7', '#ffffff', 'rgba(0,0,0,0.14)')
    texto, sub, botao = ('#f5f5f7', '#98989d', '#4a4a4d') if escuro else ('#1c1c1e', '#86868b', '#ffffff')
    return f"""
        QDialog {{ background: {fundo}; }}
        QDialog QLabel {{ color: {sub}; font-size: 12px; }}
        QDialog QLineEdit, QDialog QPlainTextEdit, QDialog QComboBox, QDialog QAbstractSpinBox {{
            background: {campo}; color: {texto}; border: 1px solid {borda}; border-radius: 6px; padding: 4px 8px;
            selection-background-color: {destaque}; selection-color: white; }}
        QDialog QLineEdit:focus, QDialog QPlainTextEdit:focus {{ border: 2px solid {destaque}; padding: 3px 7px; }}
        QComboBox::drop-down, QAbstractSpinBox::drop-down {{ border: none; width: 18px; }}
        QComboBox::down-arrow, QDateTimeEdit::down-arrow {{ image: url({_seta(sub)}); width: 10px; height: 12px; }}
        QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ width: 0; border: none; }}
        QComboBox QAbstractItemView {{ background: {campo}; color: {texto}; border: 1px solid {borda};
            selection-background-color: {destaque}; selection-color: white; outline: none; }}
        QDialog QPushButton {{ background: {botao}; color: {texto}; border: 1px solid {borda}; border-radius: 6px;
            padding: 4px 16px; min-height: 18px; }}
        QDialog QPushButton:default {{ background: {destaque}; color: white; border: none; }}
        QDialog QPushButton:pressed {{ background: {sub}; }}
        QDialog QPushButton:disabled {{ color: {sub}; }}
        QDialog QCheckBox {{ color: {texto}; spacing: 6px; }}
        QDialog QCheckBox::indicator {{ width: 14px; height: 14px; border-radius: 4px; border: 1px solid {borda};
            background: {campo}; }}
        QDialog QCheckBox::indicator:checked {{ background: {destaque}; border: 1px solid {destaque}; }}
        QDialog QListWidget {{ background: {campo}; color: {texto}; border: 1px solid {borda}; border-radius: 8px;
            outline: none; padding: 2px; }}
        QDialog QListWidget::item {{ padding: 6px 8px; border-radius: 5px; }}
        QDialog QListWidget::item:selected {{ background: {destaque}; color: white; }}
        QMessageBox {{ background: {fundo}; }}
        QMessageBox QLabel {{ color: {texto}; font-size: 13px; }}
        QMessageBox QPushButton {{ background: {botao}; color: {texto}; border: 1px solid {borda}; border-radius: 6px;
            padding: 4px 14px; }}
        QMessageBox QPushButton:default {{ background: {destaque}; color: white; border: none; }}
    """

def fonte(px, peso=QFont.Normal):
    f = QFont()
    f.setPixelSize(max(1, int(px)))
    f.setWeight(peso)
    return f


def mostrador(p, c, r, t, segundos=True, claro=None):
    """Mostrador analógico do Relógio do Mac: claro de dia, escuro à noite, ponteiro de segundos laranja."""
    dia = D.eh_dia(t) if claro is None else claro
    face, tinta = (QColor('#ffffff'), QColor('#1c1c1e')) if dia else (QColor('#1c1c1e'), QColor('#ffffff'))
    p.setPen(QPen(QColor(0, 0, 0, 45) if dia else QColor(255, 255, 255, 30), 1))
    p.setBrush(face)
    p.drawEllipse(c, r, r)
    fraco = QColor(tinta)
    fraco.setAlpha(110)
    for k in range(60):
        a = k * math.pi / 30
        forte = k % 5 == 0
        p.setPen(QPen(tinta if forte else fraco, max(1.0, r * (0.025 if forte else 0.01)), Qt.SolidLine, Qt.RoundCap))
        r1 = r * (0.86 if forte else 0.9)
        p.drawLine(QPointF(c.x() + r1 * math.sin(a), c.y() - r1 * math.cos(a)),
                   QPointF(c.x() + r * 0.94 * math.sin(a), c.y() - r * 0.94 * math.cos(a)))
    if r > 50:
        p.setPen(tinta)
        p.setFont(fonte(r * 0.17, QFont.Medium))
        for k in range(1, 13):
            a = k * math.pi / 6
            q = QRectF(0, 0, r * 0.4, r * 0.3)
            q.moveCenter(QPointF(c.x() + r * 0.7 * math.sin(a), c.y() - r * 0.7 * math.cos(a)))
            p.drawText(q, Qt.AlignCenter, str(k))
    ah = ((t.hour % 12) + t.minute / 60) * math.pi / 6
    am = (t.minute + t.second / 60) * math.pi / 30
    p.setPen(QPen(tinta, max(2.0, r * 0.06), Qt.SolidLine, Qt.RoundCap))
    p.drawLine(c, QPointF(c.x() + r * 0.5 * math.sin(ah), c.y() - r * 0.5 * math.cos(ah)))
    p.setPen(QPen(tinta, max(1.6, r * 0.04), Qt.SolidLine, Qt.RoundCap))
    p.drawLine(c, QPointF(c.x() + r * 0.78 * math.sin(am), c.y() - r * 0.78 * math.cos(am)))
    if segundos:
        a = t.second * math.pi / 30
        p.setPen(QPen(LARANJA, max(1.0, r * 0.018), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(c.x() - r * 0.15 * math.sin(a), c.y() + r * 0.15 * math.cos(a)),
                   QPointF(c.x() + r * 0.86 * math.sin(a), c.y() - r * 0.86 * math.cos(a)))
    p.setPen(Qt.NoPen)
    p.setBrush(LARANJA)
    p.drawEllipse(c, max(2.0, r * 0.045), max(2.0, r * 0.045))


def simbolo(p, nome, r, cor, larg=1.8):
    """Símbolos desenhados (+, sino, lápis, lixeira, menos)."""
    p.save()
    p.setPen(QPen(cor, larg, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    c, s = r.center(), min(r.width(), r.height())
    k = s * 0.3
    if nome == '+':
        p.drawLine(QPointF(c.x() - k, c.y()), QPointF(c.x() + k, c.y()))
        p.drawLine(QPointF(c.x(), c.y() - k), QPointF(c.x(), c.y() + k))
    elif nome == '-':
        p.drawLine(QPointF(c.x() - k, c.y()), QPointF(c.x() + k, c.y()))
    elif nome == 'sino':
        cam = QPainterPath()
        x, y, w = c.x(), c.y(), s * 0.36
        cam.moveTo(x, y - w * 1.1)
        cam.cubicTo(x + w, y - w * 1.1, x + w * 0.9, y + w * 0.1, x + w * 1.15, y + w * 0.7)
        cam.lineTo(x - w * 1.15, y + w * 0.7)
        cam.cubicTo(x - w * 0.9, y + w * 0.1, x - w, y - w * 1.1, x, y - w * 1.1)
        p.setBrush(cor)
        p.setPen(Qt.NoPen)
        p.drawPath(cam)
        p.drawEllipse(QPointF(x, y + w * 0.95), w * 0.28, w * 0.28)
    p.restore()


class Chave(QWidget):
    """Interruptor verde do macOS."""
    mudou = pyqtSignal(bool)

    def __init__(self, ligado=False, pai=None):
        super().__init__(pai)
        self.ligado = ligado
        self.cores = Cores(True)
        self.setFixedSize(38, 22)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(Qt.NoPen)
        p.setBrush(VERDE if self.ligado else self.cores.trilho)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 4
        x = r.right() - d - 2 if self.ligado else r.left() + 2
        p.setBrush(QColor('white'))
        p.drawEllipse(QRectF(x, r.top() + 2, d, d))

    def mouseReleaseEvent(self, e):
        if self.rect().contains(e.pos()):
            self.ligado = not self.ligado
            self.update()
            self.mudou.emit(self.ligado)


class BotaoRedondo(QWidget):
    """Botão redondo do Cronômetro/Timer (Iniciar verde, Parar vermelho, Volta/Zerar cinza)."""
    clicado = pyqtSignal()

    def __init__(self, texto, cor=None, pai=None, tam=78):
        super().__init__(pai)
        self.texto, self.cor, self.ativo = texto, cor, True
        self.cores = Cores(True)
        self.setFixedSize(tam, tam)
        self.setCursor(Qt.PointingHandCursor)
        self._baixo = False

    def definir(self, texto, cor=None, ativo=True):
        self.texto, self.cor, self.ativo = texto, cor, ativo
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        if self.cor is not None:
            fundo = QColor(self.cor)
            fundo.setAlpha(70 if self.cores.escuro else 50)
            texto = QColor(self.cor) if self.cores.escuro else QColor(self.cor).darker(125)
        else:
            fundo, texto = QColor(self.cores.botao), QColor(self.cores.texto)
        if not self.ativo:
            texto.setAlpha(90)
        if self._baixo:
            fundo = fundo.lighter(130) if self.cores.escuro else fundo.darker(115)
        p.setPen(Qt.NoPen)
        p.setBrush(fundo)
        p.drawEllipse(r)
        p.setPen(QPen(fundo, 2))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(r.adjusted(-1.5, -1.5, 1.5, 1.5))
        p.setPen(texto)
        p.setFont(fonte(15))
        p.drawText(r, Qt.AlignCenter, self.texto)

    def mousePressEvent(self, e):
        if self.ativo:
            self._baixo = True
            self.update()

    def mouseReleaseEvent(self, e):
        b, self._baixo = self._baixo, False
        self.update()
        if b and self.ativo and self.rect().contains(e.pos()):
            self.clicado.emit()


class Abas(QWidget):
    """Seletor de abas no centro da barra (como o do Relógio do Ventura)."""
    escolhida = pyqtSignal(str)

    def __init__(self, pai=None):
        super().__init__(pai)
        self.atual = 'mundial'
        self.cores = Cores(True)
        self.setFixedHeight(30)
        self.setMinimumWidth(460)

    def rets(self):
        w = self.width() / len(ABAS)
        return [QRectF(i * w, 0, w, self.height()) for i in range(len(ABAS))]

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        for (k, nome, _a), r in zip(ABAS, self.rets()):
            if k == self.atual:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 34) if c.escuro else QColor(0, 0, 0, 20))
                p.drawRoundedRect(r.adjusted(4, 2, -4, -2), 7, 7)
            p.setPen(c.texto if k == self.atual else c.sub)
            p.setFont(fonte(13, QFont.DemiBold if k == self.atual else QFont.Normal))
            p.drawText(r, Qt.AlignCenter, nome)

    def mousePressEvent(self, e):
        for (k, _n, _a), r in zip(ABAS, self.rets()):
            if r.contains(QPointF(e.pos())):
                self.escolhida.emit(k)


class BotaoBarra(QPushButton):
    def __init__(self, simb, dica, pai=None):
        super().__init__(pai)
        self.simb = simb
        self.cores = Cores(True)
        self.setFixedSize(32, 28)
        self.setToolTip(dica)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFlat(True)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.underMouse() or self.isDown():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 28) if self.cores.escuro else QColor(0, 0, 0, 18))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, 6)
        if self.simb in ('+', '-'):
            simbolo(p, self.simb, QRectF(self.rect()).adjusted(6, 4, -6, -4), self.cores.texto, 1.8)
        else:
            p.setPen(self.cores.texto if self.isEnabled() else self.cores.sub)
            p.setFont(fonte(13))
            p.drawText(self.rect(), Qt.AlignCenter, self.simb)


# ---------------------------------------------------------------- Relógio Mundial
class GradeCidades(QWidget):
    remover = pyqtSignal(int)
    mover = pyqtSignal(int, int)
    CARTAO = QSize(196, 236)

    def __init__(self, pai=None):
        super().__init__(pai)
        self.cidades = []
        self.editando = False
        self.cores = Cores(True)
        self.agora = None              # relógio falso (testes)

    def colunas(self):
        return max(1, (self.width() - 24) // (self.CARTAO.width() + 16))

    def ret_cartao(self, i):
        n = self.colunas()
        larg = n * self.CARTAO.width() + (n - 1) * 16
        x0 = max(12, (self.width() - larg) / 2)
        lin, col = divmod(i, n)
        return QRectF(x0 + col * (self.CARTAO.width() + 16), 20 + lin * (self.CARTAO.height() + 16),
                      self.CARTAO.width(), self.CARTAO.height())

    def ajustar(self):
        n = len(self.cidades)
        linhas = max(1, math.ceil(n / self.colunas()))
        self.setMinimumHeight(int(40 + linhas * (self.CARTAO.height() + 16)))
        self.update()

    def resizeEvent(self, e):
        self.ajustar()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        agora = self.agora or datetime.now(timezone.utc)
        if not self.cidades:
            p.setPen(c.sub)
            p.setFont(fonte(15))
            p.drawText(QRectF(self.rect()), Qt.AlignCenter, 'Nenhuma cidade.\nClique em + para adicionar.')
            return
        for i, cid in enumerate(self.cidades):
            r = self.ret_cartao(i)
            try:
                t = D.hora_em(cid['fuso'], agora)
                dia, h = D.diferenca(cid['fuso'], agora)
            except Exception:
                continue
            mostrador(p, QPointF(r.center().x(), r.top() + 82), 74, t)
            p.setPen(c.texto)
            p.setFont(fonte(15, QFont.DemiBold))
            fm = QFontMetricsF(p.font())
            p.drawText(QRectF(r.left(), r.top() + 166, r.width(), 22), Qt.AlignCenter,
                       fm.elidedText(cid.get('nome', ''), Qt.ElideRight, r.width() - 8))
            p.setPen(c.sub)
            p.setFont(fonte(12))
            p.drawText(QRectF(r.left(), r.top() + 188, r.width(), 18), Qt.AlignCenter, D.texto_diferenca(dia, h))
            p.drawText(QRectF(r.left(), r.top() + 206, r.width(), 18), Qt.AlignCenter, t.strftime('%H:%M'))
            if self.editando:
                b = self.ret_remover(i)
                p.setPen(Qt.NoPen)
                p.setBrush(VERMELHO)
                p.drawEllipse(b)
                simbolo(p, '-', b, QColor('white'), 2.2)

    def ret_remover(self, i):
        r = self.ret_cartao(i)
        return QRectF(r.left() + 14, r.top() + 6, 22, 22)

    def indice_em(self, pt):
        for i in range(len(self.cidades)):
            if self.ret_cartao(i).contains(pt):
                return i
        return -1

    def mousePressEvent(self, e):
        pt = QPointF(e.pos())
        if self.editando:
            for i in range(len(self.cidades)):
                if self.ret_remover(i).contains(pt):
                    self.remover.emit(i)
                    return

    def contextMenuEvent(self, e):
        i = self.indice_em(QPointF(e.pos()))
        if i < 0:
            return
        m = macmenu.Menu('', self) if macmenu else QMenu(self)
        if i > 0:
            m.addAction('Mover para a Esquerda', lambda: self.mover.emit(i, i - 1))
        if i < len(self.cidades) - 1:
            m.addAction('Mover para a Direita', lambda: self.mover.emit(i, i + 1))
        m.addSeparator()
        m.addAction('Remover ' + self.cidades[i].get('nome', ''), lambda: self.remover.emit(i))
        m.exec_(e.globalPos())


class BuscaCidade(QDialog):
    """Folha 'Adicionar cidade': campo de busca e resultados com país e diferença de horário."""

    def __init__(self, pai=None):
        super().__init__(pai)
        self.setWindowTitle('Adicionar Cidade')
        self.setModal(True)
        self.resize(420, 420)
        v = QVBoxLayout(self)
        self.campo = QLineEdit()
        self.campo.setPlaceholderText('Buscar cidade ou fuso')
        self.campo.setClearButtonEnabled(True)
        v.addWidget(self.campo)
        self.lista = QListWidget()
        self.lista.setObjectName('resultados')
        v.addWidget(self.lista, 1)
        h = QHBoxLayout()
        h.addStretch(1)
        b = QPushButton('Cancelar')
        b.clicked.connect(self.reject)
        self.ok = QPushButton('Adicionar')
        self.ok.setDefault(True)
        self.ok.clicked.connect(self.accept)
        h.addWidget(b)
        h.addWidget(self.ok)
        v.addLayout(h)
        self.campo.textChanged.connect(self.buscar)
        self.lista.itemDoubleClicked.connect(lambda *_: self.accept())
        self.buscar('')

    def buscar(self, t):
        self.lista.clear()
        agora = datetime.now(timezone.utc)
        for c in D.buscar_cidades(t):
            try:
                dia, h = D.diferenca(c['fuso'], agora)
                extra = D.texto_diferenca(dia, h)
            except Exception:
                continue
            it = QListWidgetItem(f"{c['nome']}, {c['pais']}    ·    {extra}")
            it.setData(Qt.UserRole, c)
            self.lista.addItem(it)
        if self.lista.count():
            self.lista.setCurrentRow(0)
        self.ok.setEnabled(self.lista.count() > 0)

    def escolhida(self):
        it = self.lista.currentItem()
        return it.data(Qt.UserRole) if it else None


class PaginaMundial(QScrollArea):
    def __init__(self, pai=None):
        super().__init__(pai)
        self.setWidgetResizable(True)
        self.setFrameShape(QScrollArea.NoFrame)
        self.grade = GradeCidades()
        self.setWidget(self.grade)
        self.grade.remover.connect(self.remover)
        self.grade.mover.connect(self.mover)
        self.carregar()

    def carregar(self):
        self.grade.cidades = D.ler_cidades()
        self.grade.ajustar()

    def adicionar(self, c):
        if not c:
            return
        cs = self.grade.cidades
        if not any(x['fuso'] == c['fuso'] and x['nome'] == c['nome'] for x in cs):
            cs.append({'nome': c['nome'], 'fuso': c['fuso']})
            D.gravar_cidades(cs)
        self.grade.ajustar()

    def remover(self, i):
        if 0 <= i < len(self.grade.cidades):
            del self.grade.cidades[i]
            D.gravar_cidades(self.grade.cidades)
            self.grade.ajustar()

    def mover(self, i, j):
        cs = self.grade.cidades
        cs.insert(j, cs.pop(i))
        D.gravar_cidades(cs)
        self.grade.update()


# ---------------------------------------------------------------- Alarmes
class EditorAlarme(QDialog):
    def __init__(self, alarme, novo, tocar, pai=None):
        super().__init__(pai)
        self.a = dict(alarme)
        self.tocar = tocar
        self.excluir = False
        self.setWindowTitle('Novo Alarme' if novo else 'Editar Alarme')
        self.setModal(True)
        v = QVBoxLayout(self)
        v.setSpacing(10)
        self.hora = QTimeEdit(QTime(self.a['hora'], self.a['minuto']))
        self.hora.setDisplayFormat('HH:mm')
        self.hora.setObjectName('horaGrande')
        self.hora.setAlignment(Qt.AlignCenter)
        v.addWidget(self.hora)
        v.addWidget(QLabel('Repetir'))
        h = QHBoxLayout()
        self.dias = []
        for i, d in enumerate(['S', 'T', 'Q', 'Q', 'S', 'S', 'D']):
            b = QPushButton(d)
            b.setCheckable(True)
            b.setChecked(i in self.a.get('dias', []))
            b.setObjectName('dia')
            b.setFixedSize(32, 32)
            b.setToolTip(D.DIAS_LONGOS[i])
            h.addWidget(b)
            self.dias.append(b)
        v.addLayout(h)
        v.addWidget(QLabel('Rótulo'))
        self.rotulo = QLineEdit(self.a.get('rotulo', 'Alarme'))
        v.addWidget(self.rotulo)
        v.addWidget(QLabel('Som'))
        self.som = QComboBox()
        self.som.addItems(D.nomes_sons())
        self.som.setCurrentText(self.a.get('som') or D.som_padrao())
        self.som.activated.connect(lambda *_: self.tocar(self.som.currentText()))
        v.addWidget(self.som)
        self.adiar = QCheckBox('Adiar (9 min)')
        self.adiar.setChecked(self.a.get('adiar', True))
        v.addWidget(self.adiar)
        h = QHBoxLayout()
        if not novo:
            b = QPushButton('Apagar Alarme')
            b.setObjectName('apagar')
            b.clicked.connect(self._excluir)
            h.addWidget(b)
        h.addStretch(1)
        b = QPushButton('Cancelar')
        b.clicked.connect(self.reject)
        h.addWidget(b)
        b = QPushButton('Salvar')
        b.setDefault(True)
        b.clicked.connect(self.accept)
        h.addWidget(b)
        v.addLayout(h)

    def _excluir(self):
        self.excluir = True
        self.accept()

    def resultado(self):
        t = self.hora.time()
        self.a.update(hora=t.hour(), minuto=t.minute(), rotulo=self.rotulo.text().strip() or 'Alarme',
                      dias=[i for i, b in enumerate(self.dias) if b.isChecked()], som=self.som.currentText(),
                      adiar=self.adiar.isChecked(), ligado=True, adiado_ate=None)
        return self.a


class ListaAlarmes(QWidget):
    editar = pyqtSignal(int)
    alternar = pyqtSignal(int, bool)
    ALT = 84

    def __init__(self, pai=None):
        super().__init__(pai)
        self.alarmes = []
        self.cores = Cores(True)
        self.chaves = []

    def definir(self, alarmes):
        self.alarmes = alarmes
        for ch in self.chaves:
            ch.deleteLater()
        self.chaves = []
        for i, a in enumerate(alarmes):
            ch = Chave(a.get('ligado', False), self)
            ch.cores = self.cores
            ch.mudou.connect(lambda v, i=i: self.alternar.emit(i, v))
            ch.show()
            self.chaves.append(ch)
        self.setMinimumHeight(max(200, 60 + len(alarmes) * self.ALT))
        self._posicionar()
        self.update()

    def _posicionar(self):
        for i, ch in enumerate(self.chaves):
            r = self.ret_linha(i)
            ch.move(int(r.right() - 54), int(r.center().y() - 11))

    def resizeEvent(self, e):
        self._posicionar()

    def ret_linha(self, i):
        x0 = max(24, (self.width() - 640) / 2)
        return QRectF(x0, 50 + i * self.ALT, min(640, self.width() - 48), self.ALT)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        agora = datetime.now()
        ligados = [D.proximo_disparo(a, agora) for a in self.alarmes if a.get('ligado')]
        ligados = [t for t in ligados if t]
        p.setFont(fonte(13))
        p.setPen(c.sub)
        r0 = self.ret_linha(0)
        txt = ('Próximo alarme ' + D.texto_falta(min(ligados), agora)) if ligados else \
            ('Nenhum alarme' if not self.alarmes else 'Nenhum alarme ligado')
        p.drawText(QRectF(r0.left(), 14, r0.width(), 26), Qt.AlignLeft | Qt.AlignVCenter, txt)
        for i, a in enumerate(self.alarmes):
            r = self.ret_linha(i)
            liga = a.get('ligado')
            p.setPen(c.texto if liga else c.sub)
            p.setFont(fonte(44, QFont.Light))
            p.drawText(QRectF(r.left(), r.top() + 4, r.width() - 80, 52), Qt.AlignLeft | Qt.AlignVCenter,
                       f"{a['hora']:02d}:{a['minuto']:02d}")
            p.setFont(fonte(13))
            p.setPen(c.sub)
            sub = a.get('rotulo') or 'Alarme'
            if a.get('dias'):
                sub += ', ' + D.texto_dias(a['dias'])
            if a.get('adiado_ate'):
                sub += ' · adiado até ' + datetime.fromtimestamp(a['adiado_ate']).strftime('%H:%M')
            p.drawText(QRectF(r.left(), r.top() + 56, r.width() - 80, 20), Qt.AlignLeft | Qt.AlignVCenter, sub)
            p.setPen(QPen(c.linha, 1))
            p.drawLine(QPointF(r.left(), r.bottom()), QPointF(r.right(), r.bottom()))

    def indice_em(self, pt):
        for i in range(len(self.alarmes)):
            if self.ret_linha(i).contains(pt):
                return i
        return -1

    def mouseDoubleClickEvent(self, e):
        i = self.indice_em(QPointF(e.pos()))
        if i >= 0:
            self.editar.emit(i)

    def contextMenuEvent(self, e):
        i = self.indice_em(QPointF(e.pos()))
        if i < 0:
            return
        m = macmenu.Menu('', self) if macmenu else QMenu(self)
        m.addAction('Editar…', lambda: self.editar.emit(i))
        m.addAction('Apagar', lambda: self.parent_pagina.apagar(i))
        m.exec_(e.globalPos())


class PaginaAlarmes(QScrollArea):
    def __init__(self, tocar, pai=None):
        super().__init__(pai)
        self.tocar = tocar
        self.setWidgetResizable(True)
        self.setFrameShape(QScrollArea.NoFrame)
        self.lista = ListaAlarmes()
        self.lista.parent_pagina = self
        self.setWidget(self.lista)
        self.lista.editar.connect(self.editar)
        self.lista.alternar.connect(self.alternar)
        self.carregar()

    def carregar(self):
        al = D.ler_alarmes()
        al.sort(key=lambda a: (a['hora'], a['minuto']))
        self.lista.definir(al)

    def salvar(self):
        D.gravar_alarmes(self.lista.alarmes)
        self.carregar()

    def novo(self, dialogo=True):
        a = D.novo_alarme()
        if dialogo:
            d = EditorAlarme(a, True, self.tocar, self.window())
            if d.exec_() != QDialog.Accepted:
                return None
            a = d.resultado()
        self.lista.alarmes.append(a)
        self.salvar()
        return a

    def editar(self, i):
        d = EditorAlarme(self.lista.alarmes[i], False, self.tocar, self.window())
        if d.exec_() == QDialog.Accepted:
            if d.excluir:
                self.apagar(i)
                return
            self.lista.alarmes[i] = d.resultado()
            self.salvar()

    def apagar(self, i):
        del self.lista.alarmes[i]
        self.salvar()

    def alternar(self, i, v):
        self.lista.alarmes[i]['ligado'] = v
        self.lista.alarmes[i]['adiado_ate'] = None
        D.gravar_alarmes(self.lista.alarmes)
        self.lista.update()


# ---------------------------------------------------------------- Cronômetro
class MostradorCronometro(QWidget):
    alternado = pyqtSignal()

    def __init__(self, crono, pai=None):
        super().__init__(pai)
        self.crono = crono
        self.analogico = False
        self.cores = Cores(True)
        self.setMinimumHeight(220)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip('Clique para alternar entre analógico e digital')

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        t = self.crono.tempo()
        if not self.analogico:
            p.setPen(c.texto)
            txt = D.fmt_cronometro(t)
            px = min(self.height() * 0.55, self.width() / (len(txt) * 0.62))
            f = fonte(px, QFont.Light)
            f.setStyleStrategy(QFont.PreferAntialias)
            p.setFont(f)
            # dígitos de largura fixa: cada caractere numa casa, para não "dançar"
            fm = QFontMetricsF(f)
            w0 = fm.horizontalAdvance('0')
            larg = sum(w0 if ch.isdigit() else fm.horizontalAdvance(ch) for ch in txt)
            x = (self.width() - larg) / 2
            for ch in txt:
                w = w0 if ch.isdigit() else fm.horizontalAdvance(ch)
                p.drawText(QRectF(x, 0, w, self.height()), Qt.AlignCenter, ch)
                x += w
            return
        r = min(self.width(), self.height()) / 2 - 8
        cen = QPointF(self.width() / 2, self.height() / 2)
        p.setPen(QPen(c.linha, 1))
        p.setBrush(c.cartao)
        p.drawEllipse(cen, r, r)
        for k in range(240):
            a = k * math.pi / 120
            forte = k % 20 == 0
            meio = k % 4 == 0
            p.setPen(QPen(c.texto if forte else c.sub, 1.6 if forte else 0.8))
            r1 = r * (0.86 if forte else 0.9 if meio else 0.93)
            p.drawLine(QPointF(cen.x() + r1 * math.sin(a), cen.y() - r1 * math.cos(a)),
                       QPointF(cen.x() + r * 0.96 * math.sin(a), cen.y() - r * 0.96 * math.cos(a)))
        p.setPen(c.texto)
        p.setFont(fonte(r * 0.11))
        for k in range(12):
            a = k * math.pi / 6
            q = QRectF(0, 0, r * 0.3, r * 0.2)
            q.moveCenter(QPointF(cen.x() + r * 0.74 * math.sin(a), cen.y() - r * 0.74 * math.cos(a)))
            p.drawText(q, Qt.AlignCenter, str(k * 5 or 60))
        # pequeno mostrador dos minutos
        pc = QPointF(cen.x(), cen.y() - r * 0.36)
        pr = r * 0.2
        p.setPen(QPen(c.sub, 0.8))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(pc, pr, pr)
        for k in range(30):
            a = k * math.pi / 15
            p.drawLine(QPointF(pc.x() + pr * 0.85 * math.sin(a), pc.y() - pr * 0.85 * math.cos(a)),
                       QPointF(pc.x() + pr * math.sin(a), pc.y() - pr * math.cos(a)))
        am = (t / 60 % 30) * math.pi / 15
        p.setPen(QPen(LARANJA, 2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(pc, QPointF(pc.x() + pr * 0.9 * math.sin(am), pc.y() - pr * 0.9 * math.cos(am)))
        p.setPen(c.texto)
        p.setFont(fonte(r * 0.12, QFont.Light))
        p.drawText(QRectF(cen.x() - r, cen.y() + r * 0.25, 2 * r, r * 0.25), Qt.AlignCenter, D.fmt_cronometro(t))
        # volta atual (azul) e ponteiro principal (laranja)
        if self.crono.voltas:
            av = (self.crono.volta_atual() % 60) * math.pi / 30
            p.setPen(QPen(QColor('#0a84ff'), 1.6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(cen, QPointF(cen.x() + r * 0.9 * math.sin(av), cen.y() - r * 0.9 * math.cos(av)))
        a = (t % 60) * math.pi / 30
        p.setPen(QPen(LARANJA, 2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cen.x() - r * 0.12 * math.sin(a), cen.y() + r * 0.12 * math.cos(a)),
                   QPointF(cen.x() + r * 0.92 * math.sin(a), cen.y() - r * 0.92 * math.cos(a)))
        p.setPen(Qt.NoPen)
        p.setBrush(LARANJA)
        p.drawEllipse(cen, 4, 4)

    def mouseReleaseEvent(self, e):
        self.analogico = not self.analogico
        self.update()
        self.alternado.emit()


class TabelaVoltas(QWidget):
    ALT = 36

    def __init__(self, crono, pai=None):
        super().__init__(pai)
        self.crono = crono
        self.cores = Cores(True)

    def linhas(self):
        """[(número, tempo, cor|None)] da mais nova para a mais antiga; a primeira é a volta em andamento."""
        cr = self.crono
        if not cr.voltas and not cr.tempo():
            return []
        melhor, pior = cr.melhor_pior()
        r = [(len(cr.voltas) + 1, cr.volta_atual(), None)]
        for i in range(len(cr.voltas) - 1, -1, -1):
            cor = VERDE if i == melhor else VERMELHO if i == pior else None
            r.append((i + 1, cr.voltas[i], cor))
        return r

    def sizeHint(self):
        return QSize(400, max(60, len(self.linhas()) * self.ALT))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        x0 = max(24, (self.width() - 560) / 2)
        w = min(560, self.width() - 48)
        for k, (n, t, cor) in enumerate(self.linhas()):
            r = QRectF(x0, k * self.ALT, w, self.ALT)
            p.setPen(QPen(c.linha, 1))
            p.drawLine(QPointF(r.left(), r.top()), QPointF(r.right(), r.top()))
            p.setPen(cor or c.texto)
            p.setFont(fonte(14))
            p.drawText(r.adjusted(6, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, f'Volta {n}')
            p.drawText(r.adjusted(0, 0, -6, 0), Qt.AlignRight | Qt.AlignVCenter, D.fmt_cronometro(t))


class PaginaCronometro(QWidget):
    def __init__(self, pai=None):
        super().__init__(pai)
        self.crono = D.Cronometro()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 16, 0, 0)
        self.mostra = MostradorCronometro(self.crono)
        v.addWidget(self.mostra, 3)
        h = QHBoxLayout()
        h.setContentsMargins(40, 0, 40, 0)
        self.b_esq = BotaoRedondo('Volta')
        self.b_dir = BotaoRedondo('Iniciar', VERDE)
        self.b_esq.clicado.connect(self.esquerdo)
        self.b_dir.clicado.connect(self.iniciar_parar)
        h.addWidget(self.b_esq)
        h.addStretch(1)
        h.addWidget(self.b_dir)
        v.addLayout(h)
        self.voltas = TabelaVoltas(self.crono)
        self.rol = QScrollArea()
        self.rol.setWidgetResizable(True)
        self.rol.setFrameShape(QScrollArea.NoFrame)
        self.rol.setWidget(self.voltas)
        v.addWidget(self.rol, 2)
        self.tique = QTimer(self, interval=40)          # 25 quadros/s só enquanto roda
        self.tique.timeout.connect(self._tique)
        self.atualizar_botoes()

    def iniciar_parar(self):
        if self.crono.rodando:
            self.crono.parar()
            self.tique.stop()
        else:
            self.crono.iniciar()
            self.tique.start()
        self.atualizar_botoes()
        self._tique()

    def esquerdo(self):
        if self.crono.rodando:
            self.crono.volta()
        else:
            self.crono.zerar()
        self.atualizar_botoes()
        self._tique()

    def atualizar_botoes(self):
        cr = self.crono
        if cr.rodando:
            self.b_dir.definir('Parar', VERMELHO)
            self.b_esq.definir('Volta')
        else:
            self.b_dir.definir('Retomar' if cr.tempo() else 'Iniciar', VERDE)
            self.b_esq.definir('Zerar' if cr.tempo() else 'Volta', None, bool(cr.tempo()))

    def _tique(self):
        self.mostra.update()
        self.voltas.setMinimumHeight(self.voltas.sizeHint().height())
        self.voltas.update()


# ---------------------------------------------------------------- Timer
class AnelTimer(QWidget):
    def __init__(self, timer, pai=None):
        super().__init__(pai)
        self.timer = timer
        self.cores = Cores(True)
        self.rotulo = ''

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        r = min(self.width(), self.height()) / 2 - 14
        cen = QPointF(self.width() / 2, self.height() / 2)
        caixa = QRectF(cen.x() - r, cen.y() - r, 2 * r, 2 * r)
        p.setPen(QPen(c.trilho, 9, Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(caixa)
        fr = self.timer.fracao()
        if fr > 0:
            p.setPen(QPen(LARANJA, 9, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(caixa, 90 * 16, int(fr * 360 * 16))
        p.setPen(c.texto)
        p.setFont(fonte(r * 0.36, QFont.Light))
        p.drawText(QRectF(cen.x() - r, cen.y() - r * 0.3, 2 * r, r * 0.6), Qt.AlignCenter,
                   D.fmt_timer(self.timer.restante()))
        if self.rotulo:
            p.setPen(c.sub)
            p.setFont(fonte(r * 0.1))
            p.drawText(QRectF(cen.x() - r, cen.y() - r * 0.55, 2 * r, r * 0.2), Qt.AlignCenter, self.rotulo)
        if not self.timer.pausado and self.timer.fim:
            fim = datetime.fromtimestamp(self.timer.fim).strftime('%H:%M')
            p.setFont(fonte(r * 0.11))
            fm = QFontMetricsF(p.font())
            w = fm.horizontalAdvance(fim) + r * 0.16
            x = cen.x() - w / 2
            simbolo(p, 'sino', QRectF(x, cen.y() + r * 0.32, r * 0.12, r * 0.14), c.sub)
            p.setPen(c.sub)
            p.drawText(QRectF(x + r * 0.16, cen.y() + r * 0.3, w, r * 0.18), Qt.AlignLeft | Qt.AlignVCenter, fim)


class Roda(QWidget):
    """Seletor de número do Timer (horas, minutos, segundos): roda do mouse, clique em cima/embaixo ou setas."""
    mudou = pyqtSignal(int)

    def __init__(self, maximo, valor=0, pai=None):
        super().__init__(pai)
        self.maximo, self.valor = maximo, valor
        self.cores = Cores(True)
        self.setFixedSize(112, 132)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)

    def value(self):
        return self.valor

    def setValue(self, v):
        v = int(v) % (self.maximo + 1)
        if v != self.valor:
            self.valor = v
            self.update()
            self.mudou.emit(v)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        p.setPen(QPen(QColor('#0a84ff'), 2) if self.hasFocus() else Qt.NoPen)
        p.setBrush(c.cartao)
        p.drawRoundedRect(r, 14, 14)
        p.setPen(c.sub)
        p.setFont(fonte(17, QFont.Light))
        meio = r.center().y()
        p.drawText(QRectF(r.left(), r.top() + 4, r.width(), 26), Qt.AlignCenter,
                   f'{(self.valor - 1) % (self.maximo + 1):02d}')
        p.drawText(QRectF(r.left(), r.bottom() - 30, r.width(), 26), Qt.AlignCenter,
                   f'{(self.valor + 1) % (self.maximo + 1):02d}')
        p.setPen(c.texto)
        p.setFont(fonte(46, QFont.Light))
        p.drawText(QRectF(r.left(), meio - 30, r.width(), 60), Qt.AlignCenter, f'{self.valor:02d}')

    def wheelEvent(self, e):
        self.setValue(self.valor + (1 if e.angleDelta().y() > 0 else -1))

    def mousePressEvent(self, e):
        self.setFocus()
        h = self.height()
        if e.pos().y() < h * 0.3:
            self.setValue(self.valor - 1)
        elif e.pos().y() > h * 0.7:
            self.setValue(self.valor + 1)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Up:
            self.setValue(self.valor + 1)
        elif e.key() == Qt.Key_Down:
            self.setValue(self.valor - 1)
        elif e.text().isdigit():
            self.setValue((self.valor * 10 + int(e.text())) % 100 if self.valor < 10 else int(e.text()))
        else:
            super().keyPressEvent(e)


class PaginaTimer(QWidget):
    def __init__(self, tocar, parar_som, pai=None):
        super().__init__(pai)
        self.tocar, self.parar_som = tocar, parar_som
        self.timer = D.Timer()
        self.tocando = False
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 16, 24, 24)
        self.pilha = QStackedWidget()
        v.addWidget(self.pilha, 1)
        # configurar
        cfg = QWidget()
        cv = QVBoxLayout(cfg)
        cv.addStretch(1)
        h = QHBoxLayout()
        h.addStretch(1)
        self.spins = []
        for nome, maximo, val in (('horas', 23, 0), ('min', 59, 5), ('s', 59, 0)):
            col = QVBoxLayout()
            s = Roda(maximo, val)
            s.mudou.connect(lambda *_: self.atualizar())
            col.addWidget(s)
            lb = QLabel(nome)
            lb.setAlignment(Qt.AlignCenter)
            lb.setObjectName('sub')
            col.addWidget(lb)
            h.addLayout(col)
            self.spins.append(s)
        h.addStretch(1)
        cv.addLayout(h)
        cv.addSpacing(18)
        h = QHBoxLayout()
        h.addStretch(1)
        for seg, nome in PRESETS:
            b = BotaoRedondo(nome, None, tam=62)
            b.clicado.connect(lambda s=seg: self.iniciar(s))
            h.addWidget(b)
            self.__dict__.setdefault('presets', []).append(b)
        h.addStretch(1)
        cv.addLayout(h)
        cv.addSpacing(18)
        h = QHBoxLayout()
        h.addStretch(1)
        self.rotulo = QLineEdit()
        self.rotulo.setPlaceholderText('Timer')
        self.rotulo.setFixedWidth(200)
        h.addWidget(QLabel('Rótulo'))
        h.addWidget(self.rotulo)
        h.addSpacing(16)
        h.addWidget(QLabel('Ao terminar'))
        self.som = QComboBox()
        self.som.addItems(D.nomes_sons())
        self.som.setCurrentText('Cristal')
        self.som.activated.connect(lambda *_: self.tocar(self.som.currentText(), uma_vez=True))
        h.addWidget(self.som)
        h.addStretch(1)
        cv.addLayout(h)
        cv.addStretch(1)
        self.pilha.addWidget(cfg)
        # rodando
        self.anel = AnelTimer(self.timer)
        self.pilha.addWidget(self.anel)
        h = QHBoxLayout()
        h.setContentsMargins(16, 0, 16, 0)
        self.b_esq = BotaoRedondo('Cancelar')
        self.b_dir = BotaoRedondo('Iniciar', VERDE)
        self.b_esq.clicado.connect(self.cancelar)
        self.b_dir.clicado.connect(self.principal)
        h.addWidget(self.b_esq)
        h.addStretch(1)
        h.addWidget(self.b_dir)
        v.addLayout(h)
        self.tique = QTimer(self, interval=100)
        self.tique.timeout.connect(self._tique)
        self._retomar_salvo()
        self.atualizar()

    def segundos(self):
        h, m, s = (x.value() for x in self.spins)
        return h * 3600 + m * 60 + s

    def principal(self):
        if self.tocando:
            return self.parar()
        if not self.timer.ativo:
            self.iniciar(self.segundos())
        elif self.timer.pausado:
            self.timer.retomar()
            self._persistir()
        else:
            self.timer.pausar()
            self._persistir()
        self.atualizar()

    def iniciar(self, seg):
        if seg <= 0:
            return
        self.timer.iniciar(seg)
        self.anel.rotulo = self.rotulo.text().strip()
        self._persistir()
        self.tique.start()
        self.atualizar()

    def _persistir(self):
        t = self.timer
        D.gravar_timer(t.fim, self.rotulo.text().strip() or 'Timer', self.som.currentText(), t.pausado,
                       t.restante_pausa, t.total)

    def _retomar_salvo(self):
        s = D.ler_timer()
        if not s:
            return
        self.timer.total = s.get('total') or 0
        if s.get('pausado'):
            self.timer.restante_pausa = s.get('restante') or 0
        elif s.get('fim') and s['fim'] > time.time():
            self.timer.fim = s['fim']
            self.tique.start()
        else:
            return
        self.rotulo.setText(s.get('rotulo') if s.get('rotulo') != 'Timer' else '')
        self.anel.rotulo = self.rotulo.text()
        self.som.setCurrentText(s.get('som', 'Cristal'))

    def cancelar(self):
        if self.tocando:
            return self.parar()
        self.timer.cancelar()
        self.tique.stop()
        D.limpar_timer()
        self.atualizar()

    def parar(self):
        self.tocando = False
        self.parar_som()
        self.timer.cancelar()
        self.atualizar()

    def _tique(self):
        if self.timer.terminou():
            self.tique.stop()
            D.limpar_timer()            # o app toca; o serviço de alarmes não toca de novo
            self.timer.fim = None
            self.timer.restante_pausa = 0.0
            self.tocando = True
            self.tocar(self.som.currentText())
            w = self.window()
            if w:
                w.show()
                w.raise_()
                w.activateWindow()
        self.anel.update()
        self.atualizar()

    def atualizar(self):
        t = self.timer
        self.pilha.setCurrentIndex(1 if t.ativo or self.tocando else 0)
        if self.tocando:
            self.b_dir.definir('Parar', VERMELHO)
            self.b_esq.definir('Cancelar', None, False)
        elif not t.ativo:
            self.b_dir.definir('Iniciar', VERDE, self.segundos() > 0)
            self.b_esq.definir('Cancelar', None, False)
        else:
            self.b_dir.definir('Retomar' if t.pausado else 'Pausar', VERDE if t.pausado else LARANJA)
            self.b_esq.definir('Cancelar')


# ---------------------------------------------------------------- janela
class Relogio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(NOME)
        self.escuro = None
        self.toque = None
        central = QWidget()
        central.setObjectName('central')
        self.setCentralWidget(central)
        v = QVBoxLayout(central)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        barra = QWidget()
        barra.setObjectName('barra')
        barra.setAttribute(Qt.WA_StyledBackground, True)
        barra.setFixedHeight(52)
        h = QHBoxLayout(barra)
        h.setContentsMargins(12, 0, 12, 0)
        self.b_editar = BotaoBarra('Editar', 'Editar')
        self.b_editar.setFixedWidth(60)
        self.b_editar.clicked.connect(self.editar)
        h.addWidget(self.b_editar)
        h.addStretch(1)
        self.abas = Abas()
        self.abas.escolhida.connect(self.mostrar_aba)
        h.addWidget(self.abas)
        h.addStretch(1)
        self.b_mais = BotaoBarra('+', 'Adicionar')
        self.b_mais.setFixedWidth(60)
        self.b_mais.clicked.connect(self.adicionar)
        h.addWidget(self.b_mais)
        v.addWidget(barra)
        self.pilha = QStackedWidget()
        v.addWidget(self.pilha, 1)
        self.mundial = PaginaMundial()
        self.alarmes = PaginaAlarmes(self.tocar_previa)
        self.cronometro = PaginaCronometro()
        self.pag_timer = PaginaTimer(self.tocar, self.parar_som)
        self.paginas = {'mundial': self.mundial, 'alarmes': self.alarmes, 'cronometro': self.cronometro,
                        'timer': self.pag_timer}
        for k, _n, _a in ABAS:
            self.pilha.addWidget(self.paginas[k])
        self.relogio = QTimer(self, interval=1000)
        self.relogio.timeout.connect(self._segundo)
        self.relogio.start()
        self._menus()
        self.resize(860, 600)
        self.setMinimumSize(640, 480)
        self._aparencia()
        self.mostrar_aba('mundial')
        self.vigia = QFileSystemWatcher(self)
        self._vigiar()
        self.vigia.fileChanged.connect(lambda *_: (self._vigiar(), QTimer.singleShot(150, self._aparencia)))
        self.vigia.directoryChanged.connect(lambda *_: (self._vigiar(), QTimer.singleShot(150, self._aparencia)))
        # os alarmes mudam pelo serviço (adiar, desligar depois de tocar): recarrega
        self.vigia_dados = QFileSystemWatcher([D.dir_dados()], self)
        self.vigia_dados.directoryChanged.connect(lambda *_: QTimer.singleShot(300, self._recarregar))

    def _recarregar(self):
        if self.alarmes.lista.alarmes != D.ler_alarmes():
            self.alarmes.carregar()

    def _vigiar(self):
        for p in (APARENCIA, os.path.dirname(APARENCIA)):
            if os.path.exists(p) and p not in self.vigia.files() + self.vigia.directories():
                self.vigia.addPath(p)

    def _todos_pintaveis(self):
        r = [self.abas, self.b_editar, self.b_mais, self.mundial.grade, self.alarmes.lista,
             self.cronometro.mostra, self.cronometro.voltas, self.cronometro.b_esq, self.cronometro.b_dir,
             self.pag_timer.anel, self.pag_timer.b_esq, self.pag_timer.b_dir] + self.alarmes.lista.chaves
        return r + getattr(self.pag_timer, 'presets', []) + self.pag_timer.spins

    def _aparencia(self):
        escuro = tema_escuro()
        if escuro == self.escuro:
            return
        self.escuro = escuro
        c = Cores(escuro)
        QApplication.instance().setPalette(paleta(escuro))
        for w in self._todos_pintaveis():
            w.cores = c
            w.update()
        hx = lambda q: q.name()        # noqa: E731
        self.setStyleSheet(f"""
            QMainWindow, QWidget#central, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {hx(c.fundo)}; }}
            QWidget#barra {{ background: {hx(c.barra)}; border-bottom: 1px solid {'#000' if escuro else '#d4d4d8'}; }}
            QLabel {{ color: {hx(c.sub)}; font-size: 12px; }}
            QComboBox::drop-down {{ border: none; width: 18px; }}
            QComboBox::down-arrow {{ image: url({_seta(hx(c.sub))}); width: 10px; height: 12px; }}
            QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
            QScrollBar::handle:vertical {{ background: {'rgba(255,255,255,70)' if escuro else 'rgba(0,0,0,60)'};
                                           border-radius: 3px; min-height: 30px; }}
            QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page
                {{ background: none; height: 0; width: 0; }}
            QLineEdit, QComboBox, QTimeEdit {{ background: {hx(c.cartao)}; color: {hx(c.texto)}; border: 1px solid
                             {c.linha.name(QColor.HexArgb)}; border-radius: 6px; padding: 3px 8px; }}
        """ + css_formularios(escuro, '#ff9f0a') + f"""
            QTimeEdit#horaGrande {{ font-size: 44px; font-weight: 300; padding: 4px 16px; }}
            QTimeEdit#horaGrande::down-arrow {{ image: none; width: 0; }}
            QPushButton#dia {{ border-radius: 16px; padding: 0; min-height: 32px; max-height: 32px; min-width: 32px;
                               max-width: 32px; font-weight: 600; }}
            QPushButton#dia:checked {{ background: #ff9f0a; color: white; border: none; }}
            QPushButton#apagar {{ color: #ff453a; }}
        """)
        self.update()

    def changeEvent(self, e):
        if e.type() == QEvent.ApplicationPaletteChange and not getattr(self, '_pintando', False):
            self._pintando = True
            esc, self.escuro = self.escuro, None
            self._aparencia() if tema_escuro() != esc else setattr(self, 'escuro', esc)
            self._pintando = False
        super().changeEvent(e)

    # ---------- abas
    def mostrar_aba(self, k):
        self.aba = k
        self.abas.atual = k
        self.abas.update()
        self.pilha.setCurrentWidget(self.paginas[k])
        self.b_mais.setVisible(k in ('mundial', 'alarmes'))
        self.b_editar.setVisible(k == 'mundial')
        for kk, a in self.a_abas.items() if hasattr(self, 'a_abas') else []:
            a.setChecked(kk == k)
        self.setWindowTitle(f'{NOME} — {dict((x, n) for x, n, _ in ABAS)[k]}')

    def adicionar(self):
        if self.aba == 'mundial':
            d = BuscaCidade(self)
            if d.exec_() == QDialog.Accepted:
                self.mundial.adicionar(d.escolhida())
        elif self.aba == 'alarmes':
            self.alarmes.novo()

    def editar(self):
        g = self.mundial.grade
        g.editando = not g.editando
        self.b_editar.simb = 'OK' if g.editando else 'Editar'
        self.b_editar.update()
        g.update()

    def _segundo(self):
        if self.aba == 'mundial':
            self.mundial.grade.update()
        elif self.aba == 'alarmes':
            self.alarmes.lista.update()

    # ---------- sons
    def tocar(self, som, uma_vez=False):
        self.parar_som()
        cmd = D.comando_tocar(D.arquivo_som(som))
        if not cmd:
            return
        self.toque = QProcess(self)
        if not uma_vez:
            t = self.toque
            fim = time.monotonic() + D.TOQUE_MAX
            t.finished.connect(lambda *_: QTimer.singleShot(500, lambda: t.start(cmd[0], cmd[1:]))
                               if self.toque is t and time.monotonic() < fim else None)
        self.toque.start(cmd[0], cmd[1:])

    def tocar_previa(self, som):
        self.tocar(som, uma_vez=True)

    def parar_som(self):
        t, self.toque = self.toque, None
        if t is not None and t.state() != QProcess.NotRunning:
            t.kill()

    # ---------- menus
    def _menus(self):
        def acao(menu, nome, atalhos, f, marcavel=False):
            a = QAction(nome, self)
            if atalhos:
                a.setShortcuts([QKeySequence(x) for x in (atalhos if isinstance(atalhos, (list, tuple)) else [atalhos])])
            a.setCheckable(marcavel)
            a.triggered.connect(lambda *_: f())
            menu.addAction(a)
            self.addAction(a)
            return a
        b = self.menuBar()
        m = b.addMenu('Arquivo')
        acao(m, 'Nova Cidade…', None, lambda: (self.mostrar_aba('mundial'), self.adicionar()))
        acao(m, 'Novo Alarme…', 'Ctrl+N', lambda: (self.mostrar_aba('alarmes'), self.adicionar()))
        m.addSeparator()
        acao(m, 'Fechar', 'Ctrl+W', self.close)
        acao(m, 'Sair do Relógio', 'Ctrl+Q', self.close)
        m = b.addMenu('Editar')
        acao(m, 'Editar Cidades', None, lambda: (self.mostrar_aba('mundial'), self.editar()))
        m = b.addMenu('Visualizar')
        g = QActionGroup(self)
        self.a_abas = {}
        for k, nome, at in ABAS:
            a = acao(m, nome, at, lambda k=k: self.mostrar_aba(k), marcavel=True)
            g.addAction(a)
            self.a_abas[k] = a
        m.addSeparator()
        self.a_analogico = acao(m, 'Cronômetro Analógico', 'Ctrl+Shift+A', self._alternar_analogico, True)
        self.cronometro.mostra.alternado.connect(lambda: self.a_analogico.setChecked(self.cronometro.mostra.analogico))
        m = b.addMenu('Cronômetro')
        acao(m, 'Iniciar ou Parar', 'Space', self._espaco)
        acao(m, 'Volta', 'Ctrl+L', lambda: self.cronometro.crono.rodando and self.cronometro.esquerdo())
        acao(m, 'Zerar', 'Ctrl+R', lambda: (self.cronometro.crono.parar(), self.cronometro.tique.stop(),
                                            self.cronometro.crono.zerar(), self.cronometro.atualizar_botoes(),
                                            self.cronometro._tique()))
        m = b.addMenu('Janela')
        acao(m, 'Minimizar', 'Ctrl+M', self.showMinimized)

    def _espaco(self):
        if self.aba == 'cronometro':
            self.cronometro.iniciar_parar()
        elif self.aba == 'timer':
            self.pag_timer.principal()

    def _alternar_analogico(self):
        m = self.cronometro.mostra
        m.analogico = self.a_analogico.isChecked()
        m.update()

    def closeEvent(self, e):
        self.parar_som()
        super().closeEvent(e)


def main():
    if '--version' in sys.argv:
        print(f'macbook-relogio {__version__}')
        return
    for k, v in (('XDG_CURRENT_DESKTOP', 'KDE'), ('KDE_FULL_SESSION', 'true'), ('KDE_SESSION_VERSION', '5')):
        os.environ.setdefault(k, v)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    app = QApplication(sys.argv)
    if macmenu:
        macmenu.instalar(app)
    app.setApplicationName(NOME)
    app.setDesktopFileName('macbook-relogio')
    app.setWindowIcon(QIcon.fromTheme('macbook-relogio', QIcon.fromTheme('chronometer')))
    j = Relogio()
    for a in sys.argv[1:]:
        if a.lstrip('-') in ('mundial', 'alarmes', 'cronometro', 'timer'):
            j.mostrar_aba(a.lstrip('-'))
        elif a == '--novo-alarme':
            j.mostrar_aba('alarmes')
            QTimer.singleShot(400, j.adicionar)
        elif a == '--nova-cidade':
            j.mostrar_aba('mundial')
            QTimer.singleShot(400, j.adicionar)
        elif a == '--analogico':
            j.a_analogico.setChecked(True)
            j._alternar_analogico()
    if os.environ.get('POMAR_RELOGIO_DEMO'):         # só para as capturas de tela das páginas do projeto
        cr = j.cronometro.crono
        cr.voltas = [25.31, 27.92, 24.86]
        cr._volta_base = sum(cr.voltas)
        cr.inicio = time.monotonic() - cr._volta_base - 9.4
        j.cronometro.tique.start()
        j.cronometro.atualizar_botoes()
        j.pag_timer.rotulo.setText('Massa')
        j.pag_timer.iniciar(1500)
        j.pag_timer.timer.fim -= 570
    j.show()
    if shutil.which('wmctrl'):
        QTimer.singleShot(250, lambda: subprocess.call(['wmctrl', '-ia', hex(int(j.winId()))],
                                                       stderr=subprocess.DEVNULL))
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
