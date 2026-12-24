#!/usr/bin/env python3
"""Testes do Relógio, sem tela (offscreen), com HOME falso e relógio falso.
Uso: python3 teste_relogio.py [caminho/do/relogio]     SO=trecho filtra os casos."""
import json
import os
import shutil
import sys
import tempfile
import traceback
from datetime import datetime, timedelta, timezone
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['MACBOOK_APARENCIA'] = 'escuro'
BASE = Path(tempfile.mkdtemp(prefix='teste-relogio-'))
os.environ['HOME'] = str(BASE)
os.environ['XDG_CONFIG_HOME'] = str(BASE / 'config')
os.environ['XDG_DATA_HOME'] = str(BASE / 'dados')
os.environ['XDG_CACHE_HOME'] = str(BASE / 'cache')
os.environ['POMAR_RELOGIO_DADOS'] = str(BASE / 'relogio')
os.environ['POMAR_RELOGIO_SONS'] = str(BASE / 'sons')
os.environ['MACBOOK_NOTIF_CONFIG'] = str(BASE / 'notif')
(BASE / 'sons').mkdir()
AQUI = Path(__file__).resolve().parent
APP = Path(sys.argv[1] if len(sys.argv) > 1 else AQUI / 'relogio.py')
for p in (str(AQUI), '/usr/local/share/pomar/relogio'):
    if os.path.isfile(os.path.join(p, 'relogio_dados.py')):
        sys.path.insert(0, p)
        break
import relogio_dados as D     # noqa: E402

casos = []


def caso(f):
    casos.append(f)
    return f


def igual(a, b, msg=''):
    assert a == b, f'{msg} esperado {b!r}, veio {a!r}'


def limpar_dados():
    shutil.rmtree(BASE / 'relogio', ignore_errors=True)


_app = None


def janela():
    global _app
    from PyQt5.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    loader = SourceFileLoader('relogio_app', str(APP))
    m = module_from_spec(spec_from_loader('relogio_app', loader))
    loader.exec_module(m)
    return _app, m


# ---------------------------------------------------------------- fusos
@caso
def fusos_e_diferencas():
    agora = datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc)
    from zoneinfo import ZoneInfo
    sp = ZoneInfo('America/Sao_Paulo')
    igual(D.hora_em('Asia/Tokyo', agora).hour, 21)
    igual(D.diferenca('Asia/Tokyo', agora, sp), ('Hoje', 12.0))
    igual(D.diferenca('Europe/Lisbon', agora, sp), ('Hoje', 4.0), 'Lisboa no verão (UTC+1)')
    inverno = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)
    igual(D.diferenca('Europe/Lisbon', inverno, sp), ('Hoje', 3.0), 'Lisboa no inverno (UTC+0)')
    tarde = datetime(2026, 7, 1, 23, 30, tzinfo=timezone.utc)          # 20:30 em SP, 08:30 do dia 2 em Tóquio
    igual(D.diferenca('Asia/Tokyo', tarde, sp), ('Amanhã', 12.0))
    igual(D.diferenca('Pacific/Honolulu', datetime(2026, 7, 1, 4, 0, tzinfo=timezone.utc), sp), ('Ontem', -7.0))
    igual(D.diferenca('Asia/Kolkata', agora, sp)[1], 8.5)
    igual(D.texto_diferenca('Hoje', 8.5), 'Hoje, +8,5 h')
    igual(D.texto_diferenca('Ontem', -7.0), 'Ontem, −7 h')
    igual(D.texto_diferenca('Hoje', 0), 'Hoje, mesmo horário')
    assert D.eh_dia(datetime(2026, 1, 1, 12)) and not D.eh_dia(datetime(2026, 1, 1, 22))


@caso
def busca_de_cidades_em_portugues():
    igual(D.buscar_cidades('toquio')[0]['fuso'], 'Asia/Tokyo')
    igual(D.buscar_cidades('Nova York')[0]['nome'], 'Nova York')
    r = D.buscar_cidades('são p')
    igual(r[0]['nome'], 'São Paulo')
    assert any(c['fuso'] == 'America/Argentina/Buenos_Aires' for c in D.buscar_cidades('buenos'))
    # fora da tabela: vem da base de fusos
    assert any(c['fuso'] == 'Pacific/Fiji' for c in D.buscar_cidades('fiji'))
    assert any(c['fuso'] == 'Asia/Tokyo' for c in D.buscar_cidades('japão')), 'busca pelo país'
    assert len(D.buscar_cidades('')) > 10
    igual(D.buscar_cidades('xyzxyz'), [])


@caso
def lista_compartilhada_com_a_central():
    limpar_dados()
    (BASE / 'notif').mkdir(exist_ok=True)
    (BASE / 'notif' / 'config.json').write_text(json.dumps({'cidades': [{'nome': 'Paris', 'fuso': 'Europe/Paris'}]}))
    igual([c['nome'] for c in D.ler_cidades()], ['Paris'], 'sem lista própria, usa a da Central')
    D.gravar_cidades([{'nome': 'Lisboa', 'fuso': 'Europe/Lisbon', 'pais': 'Portugal'}])
    igual(D.ler_cidades(), [{'nome': 'Lisboa', 'fuso': 'Europe/Lisbon'}])
    (BASE / 'notif' / 'config.json').unlink()
    os.remove(os.path.join(D.dir_dados(), 'cidades.json'))
    igual(len(D.ler_cidades()), 4, 'padrão')


# ---------------------------------------------------------------- alarmes
@caso
def proximo_disparo_com_repeticao():
    a = D.novo_alarme(7, 30)
    qua = datetime(2026, 12, 23, 6, 0)          # quarta-feira
    igual(D.proximo_disparo(a, qua), datetime(2026, 12, 23, 7, 30))
    igual(D.proximo_disparo(a, datetime(2026, 12, 23, 7, 30)), datetime(2026, 12, 24, 7, 30), 'estritamente depois')
    a['dias'] = [0, 1, 2, 3, 4]
    igual(D.proximo_disparo(a, datetime(2026, 12, 25, 8, 0)), datetime(2026, 12, 28, 7, 30), 'sexta → segunda')
    a['dias'] = [6]
    igual(D.proximo_disparo(a, qua), datetime(2026, 12, 27, 7, 30), 'domingo')
    igual(D.texto_dias([0, 1, 2, 3, 4]), 'Dias de semana')
    igual(D.texto_dias([5, 6]), 'Fins de semana')
    igual(D.texto_dias(list(range(7))), 'Todos os dias')
    igual(D.texto_dias([0, 2]), 'seg., qua.')
    igual(D.texto_dias([6]), 'Todo domingo')
    igual(D.texto_falta(datetime(2026, 1, 1, 9, 5), datetime(2026, 1, 1, 7, 0)), 'em 2 h 5 min')


class Relogio:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


@caso
def agendador_com_relogio_falso():
    limpar_dados()
    rel = Relogio(datetime(2026, 12, 23, 6, 59, 0))
    tocados = []
    ag = D.Agendador(lambda a, tipo: tocados.append((a['rotulo'], tipo)), rel)
    unico = D.novo_alarme(7, 0, 'Acordar')
    semanal = D.novo_alarme(7, 0, 'Academia', dias=[2])          # quarta
    desligado = D.novo_alarme(7, 0, 'Desligado')
    desligado['ligado'] = False
    D.gravar_alarmes([unico, semanal, desligado])
    seg = ag.verificar()
    igual(tocados, [])
    assert 1 <= seg <= 61, seg
    rel.t = datetime(2026, 12, 23, 7, 0, 1)
    ag.verificar()
    igual(sorted(tocados), [('Academia', 'alarme'), ('Acordar', 'alarme')])
    st = {a['rotulo']: a for a in D.ler_alarmes()}
    assert not st['Acordar']['ligado'], 'alarme sem repetição desliga depois de tocar'
    assert st['Academia']['ligado']
    tocados.clear()
    rel.t = datetime(2026, 12, 23, 7, 0, 30)
    ag.verificar()
    igual(tocados, [], 'não toca duas vezes no mesmo minuto')
    # adiar 9 min
    D.adiar(semanal['id'], rel.t)
    rel.t = datetime(2026, 12, 23, 7, 9, 0)
    ag.verificar()
    igual(tocados, [])
    rel.t = datetime(2026, 12, 23, 7, 9, 31)
    ag.verificar()
    igual(tocados, [('Academia', 'alarme')], 'adiado toca 9 min depois')
    assert D.ler_alarmes()[1]['adiado_ate'] is None
    # semana seguinte, mesmo alarme
    tocados.clear()
    rel.t = datetime(2026, 12, 30, 6, 59, 50)
    ag.verificar()
    rel.t = datetime(2026, 12, 30, 7, 0, 5)
    ag.verificar()
    igual(tocados, [('Academia', 'alarme')])


@caso
def alarme_perdido_ha_muito_tempo_nao_toca():
    limpar_dados()
    rel = Relogio(datetime(2026, 12, 23, 6, 0))
    tocados = []
    ag = D.Agendador(lambda a, t: tocados.append(a), rel)
    D.gravar_alarmes([D.novo_alarme(7, 0, 'X', dias=list(range(7)))])
    rel.t = datetime(2026, 12, 23, 9, 0)            # computador ficou desligado das 6 às 9
    ag.verificar()
    igual(tocados, [])


@caso
def timer_persistido_toca_pelo_servico():
    limpar_dados()
    rel = Relogio(datetime(2026, 12, 23, 10, 0, 0))
    tocados = []
    ag = D.Agendador(lambda a, tipo: tocados.append((a['rotulo'], tipo)), rel)
    D.gravar_timer(datetime(2026, 12, 23, 10, 5, 0).timestamp(), 'Chá', 'Cristal')
    s = ag.verificar()
    igual(s, 60)
    rel.t = datetime(2026, 12, 23, 10, 4, 30)
    igual(ag.espera(), 33, 'acorda 2 s depois do fim')
    rel.t = datetime(2026, 12, 23, 10, 5, 1)
    ag.verificar()
    igual(tocados, [], 'o app tem 2 s para tocar primeiro')
    rel.t = datetime(2026, 12, 23, 10, 5, 3)
    ag.verificar()
    igual(tocados, [('Chá', 'timer')])
    igual(D.ler_timer(), None)
    D.gravar_timer(None, pausado=True, restante=30)
    ag.verificar()
    igual(len(tocados), 1, 'timer pausado não toca')


# ---------------------------------------------------------------- cronômetro e timer
class Mono:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


@caso
def cronometro_e_voltas():
    m = Mono()
    c = D.Cronometro(m)
    c.iniciar()
    m.t += 10.5
    igual(c.volta(), 10.5)
    m.t += 8.25
    igual(round(c.volta(), 2), 8.25)
    m.t += 12
    c.volta()
    igual(c.melhor_pior(), (1, 2))
    c.parar()
    m.t += 100                                  # parado não conta
    igual(round(c.tempo(), 2), 30.75)
    c.iniciar()
    m.t += 1
    igual(round(c.volta_atual(), 2), 1.0)
    igual(D.fmt_cronometro(c.tempo()), '00:31,75')
    igual(D.fmt_cronometro(3725.5), '1:02:05,50')
    c.zerar()
    igual((c.tempo(), c.voltas), (0.0, []))


@caso
def timer_conta_pausa_e_termina():
    m = Mono()
    t = D.Timer(m)
    t.iniciar(90)
    igual(D.fmt_timer(t.restante()), '01:30')
    m.t += 30.2
    igual(D.fmt_timer(t.restante()), '01:00')
    t.pausar()
    m.t += 500
    igual(round(t.restante(), 1), 59.8)
    t.retomar()
    m.t += 59.8
    assert t.terminou()
    igual(t.fracao(), 0.0)
    igual(D.fmt_timer(3661), '1:01:01')
    t.cancelar()
    assert not t.ativo


@caso
def sons_proprios_gerados():
    import wave
    for n in D.SONS:
        c = D.arquivo_som(n)
        with wave.open(c) as w:
            assert w.getnframes() > w.getframerate() * 0.5, n
    assert D.arquivo_som('Inexistente').endswith('sinos.wav')


# ---------------------------------------------------------------- janela
@caso
def janela_abas_e_paginas():
    limpar_dados()
    app, R = janela()
    j = R.Relogio()
    j.resize(900, 620)
    j.show()
    for k, _n, _a in R.ABAS:
        j.mostrar_aba(k)
        app.processEvents()
        assert j.pilha.currentWidget() is j.paginas[k]
        j.grab()
    igual(j.a_abas['timer'].shortcut().toString(), 'Ctrl+4')
    igual(j.a_abas['mundial'].shortcut().toString(), 'Ctrl+1')
    # mundial: adicionar, mover, remover
    j.mostrar_aba('mundial')
    n = len(j.mundial.grade.cidades)
    j.mundial.adicionar({'nome': 'Sydney', 'fuso': 'Australia/Sydney'})
    j.mundial.adicionar({'nome': 'Sydney', 'fuso': 'Australia/Sydney'})
    igual(len(j.mundial.grade.cidades), n + 1, 'sem repetir')
    igual(D.ler_cidades()[-1]['nome'], 'Sydney')
    j.mundial.mover(n, 0)
    igual(D.ler_cidades()[0]['nome'], 'Sydney')
    j.mundial.remover(0)
    assert all(c['nome'] != 'Sydney' for c in D.ler_cidades())
    g = j.mundial.grade
    assert g.ret_cartao(0).intersected(g.ret_cartao(1)).isEmpty()
    j.close()


@caso
def janela_alarmes_cronometro_timer():
    limpar_dados()
    app, R = janela()
    j = R.Relogio()
    j.show()
    a = j.alarmes.novo(dialogo=False)
    igual(len(D.ler_alarmes()), 1)
    j.alarmes.alternar(0, False)
    assert not D.ler_alarmes()[0]['ligado']
    d = R.EditorAlarme(a, False, lambda s: None, j)
    d.dias[0].setChecked(True)
    d.rotulo.setText('Trabalho')
    r = d.resultado()
    igual((r['dias'], r['rotulo'], r['ligado']), ([0], 'Trabalho', True))
    j.alarmes.apagar(0)
    igual(D.ler_alarmes(), [])
    # cronômetro com relógio falso
    m = Mono()
    j.cronometro.crono.relogio = m
    j.cronometro.iniciar_parar()
    m.t += 5
    j.cronometro.esquerdo()                     # volta
    m.t += 3
    j.cronometro.esquerdo()
    igual(len(j.cronometro.crono.voltas), 2)
    igual([x[0] for x in j.cronometro.voltas.linhas()], [3, 2, 1])
    j.cronometro.iniciar_parar()
    igual(j.cronometro.b_esq.texto, 'Zerar')
    j.cronometro.mostra.analogico = True
    j.mostrar_aba('cronometro')
    j.grab()
    j.cronometro.esquerdo()
    igual(j.cronometro.crono.tempo(), 0.0)
    # timer: inicia, persiste para o serviço, termina e toca no app
    tocados = []
    j.pag_timer.tocar = lambda som, uma_vez=False: tocados.append(som)
    mt = Mono()
    mt.t = 1_000_000.0
    j.pag_timer.timer.relogio = mt
    j.pag_timer.iniciar(60)
    igual(D.ler_timer()['fim'], 1_000_060.0)
    igual(j.pag_timer.pilha.currentIndex(), 1)
    j.pag_timer.principal()                     # pausar
    assert D.ler_timer()['pausado']
    j.pag_timer.principal()                     # retomar
    mt.t += 61
    j.pag_timer._tique()
    igual(tocados, ['Cristal'])
    igual(D.ler_timer(), None, 'o app apaga o timer para o serviço não tocar de novo')
    igual(j.pag_timer.b_dir.texto, 'Parar')
    j.pag_timer.principal()
    igual(j.pag_timer.pilha.currentIndex(), 0)
    j.close()


@caso
def aparencia_clara_e_escura():
    app, R = janela()
    os.environ['MACBOOK_APARENCIA'] = 'claro'
    j = R.Relogio()
    assert not j.escuro and j.mundial.grade.cores.fundo.lightness() > 200
    j.grab()
    j.close()
    os.environ['MACBOOK_APARENCIA'] = 'escuro'
    j = R.Relogio()
    assert j.escuro and j.abas.cores.fundo.lightness() < 60
    j.close()


@caso
def servico_de_alarmes_carrega():
    # sem barramento de verdade: só confere que o módulo importa e decide a espera
    import importlib.util
    spec = importlib.util.spec_from_file_location('alarmes_srv', str(AQUI / 'alarmes.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.Toque and m.Alarmes


def main():
    so = os.environ.get('SO', '')
    sel = [c for c in casos if so in c.__name__]
    ok = 0
    for c in sel:
        try:
            c()
            ok += 1
            print(f'OK    relogio: {c.__name__.replace("_", " ")}')
        except Exception as e:
            print(f'FALHA relogio: {c.__name__.replace("_", " ")}\n        → {e}')
            if os.environ.get('DEPURAR'):
                traceback.print_exc()
    print(f'== Relógio: {ok}/{len(sel)} OK')
    shutil.rmtree(BASE, ignore_errors=True)
    return 0 if ok == len(sel) else 1


if __name__ == '__main__':
    sys.exit(main())
