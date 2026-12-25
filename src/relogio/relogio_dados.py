"""Relógio do Pomar OS: os dados, sem interface (usados pelo app, pelo serviço de alarmes e pela Central).

- Cidades do Relógio Mundial: ~/.local/share/pomar/relogio/cidades.json (a Central de Notificações lê a mesma lista).
  Busca em português sobre a base de fusos (zoneinfo): "Tóquio", "nova york", "Europe/Paris", "paris".
- Alarmes: ~/.local/share/pomar/relogio/alarmes.json (hora, dias, rótulo, som, adiar, ligado, adiado_ate).
- Timer em andamento: timer.json (fim em segundos epoch), para o serviço tocar mesmo com o app fechado.
- `Agendador`: o que disparar agora e quando acordar de novo (relógio injetável nos testes).
- `Cronometro` e `Timer`: contagem com relógio injetável.
- Sons próprios gerados aqui (WAV, síntese simples) e tocados pelo player do sistema (pw-play/paplay/mpv).

Ambiente: POMAR_RELOGIO_DADOS (pasta dos dados), POMAR_RELOGIO_SONS (pasta dos sons).
"""
import array
import json
import math
import os
import shutil
import time as _time
import unicodedata
import uuid
import wave

try:
    import som as _som                # comum/som.py: toques do Relógio da marca ativa (Ajustes ▸ Som)
except ImportError:
    _som = None
from datetime import datetime, timedelta, timezone

__version__ = '1.0'
DIAS = ['seg.', 'ter.', 'qua.', 'qui.', 'sex.', 'sáb.', 'dom.']          # weekday() do Python: 0 = segunda
DIAS_LONGOS = ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo']
ADIAR_MIN = 9                 # como no Mac
TOQUE_MAX = 300               # o alarme toca no máximo 5 min se ninguém parar
ATRASO_MAX = timedelta(minutes=10)     # alarme perdido há mais que isso (computador desligado) não toca


# ---------------------------------------------------------------- pastas
def dir_dados():
    d = os.environ.get('POMAR_RELOGIO_DADOS')
    if not d:
        base = os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')
        d = os.path.join(base, 'pomar', 'relogio')
    os.makedirs(d, exist_ok=True)
    return d


def _ler(nome, padrao):
    try:
        with open(os.path.join(dir_dados(), nome), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def _gravar(nome, dados):
    c = os.path.join(dir_dados(), nome)
    tmp = c + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    os.replace(tmp, c)


def sem_acento(s):
    return ''.join(c for c in unicodedata.normalize('NFD', (s or '').lower())
                   if unicodedata.category(c) != 'Mn').strip()


# ---------------------------------------------------------------- cidades
# Nomes em português (fuso, país). A busca também cobre todos os fusos da base (nome em inglês).
_TABELA = """
São Paulo|America/Sao_Paulo|Brasil;Rio de Janeiro|America/Sao_Paulo|Brasil;Brasília|America/Sao_Paulo|Brasil
Belo Horizonte|America/Sao_Paulo|Brasil;Curitiba|America/Sao_Paulo|Brasil;Porto Alegre|America/Sao_Paulo|Brasil
Florianópolis|America/Sao_Paulo|Brasil;Salvador|America/Bahia|Brasil;Recife|America/Recife|Brasil
Fortaleza|America/Fortaleza|Brasil;Natal|America/Fortaleza|Brasil;João Pessoa|America/Fortaleza|Brasil
Maceió|America/Maceio|Brasil;Aracaju|America/Maceio|Brasil;São Luís|America/Fortaleza|Brasil
Teresina|America/Fortaleza|Brasil;Belém|America/Belem|Brasil;Macapá|America/Belem|Brasil
Palmas|America/Araguaina|Brasil;Goiânia|America/Sao_Paulo|Brasil;Vitória|America/Sao_Paulo|Brasil
Campinas|America/Sao_Paulo|Brasil;Santos|America/Sao_Paulo|Brasil;Manaus|America/Manaus|Brasil
Boa Vista|America/Boa_Vista|Brasil;Porto Velho|America/Porto_Velho|Brasil;Rio Branco|America/Rio_Branco|Brasil
Cuiabá|America/Cuiaba|Brasil;Campo Grande|America/Campo_Grande|Brasil;Fernando de Noronha|America/Noronha|Brasil
Lisboa|Europe/Lisbon|Portugal;Porto|Europe/Lisbon|Portugal;Funchal|Atlantic/Madeira|Portugal
Ponta Delgada|Atlantic/Azores|Portugal;Londres|Europe/London|Reino Unido;Edimburgo|Europe/London|Reino Unido
Dublin|Europe/Dublin|Irlanda;Paris|Europe/Paris|França;Madri|Europe/Madrid|Espanha
Barcelona|Europe/Madrid|Espanha;Roma|Europe/Rome|Itália;Milão|Europe/Rome|Itália;Veneza|Europe/Rome|Itália
Berlim|Europe/Berlin|Alemanha;Munique|Europe/Berlin|Alemanha;Frankfurt|Europe/Berlin|Alemanha
Amsterdã|Europe/Amsterdam|Países Baixos;Bruxelas|Europe/Brussels|Bélgica;Zurique|Europe/Zurich|Suíça
Genebra|Europe/Zurich|Suíça;Viena|Europe/Vienna|Áustria;Praga|Europe/Prague|Tchéquia
Varsóvia|Europe/Warsaw|Polônia;Budapeste|Europe/Budapest|Hungria;Atenas|Europe/Athens|Grécia
Estocolmo|Europe/Stockholm|Suécia;Oslo|Europe/Oslo|Noruega;Copenhague|Europe/Copenhagen|Dinamarca
Helsinque|Europe/Helsinki|Finlândia;Moscou|Europe/Moscow|Rússia;São Petersburgo|Europe/Moscow|Rússia
Kiev|Europe/Kyiv|Ucrânia;Istambul|Europe/Istanbul|Turquia;Reykjavík|Atlantic/Reykjavik|Islândia
Nova York|America/New_York|Estados Unidos;Washington|America/New_York|Estados Unidos
Boston|America/New_York|Estados Unidos;Miami|America/New_York|Estados Unidos;Orlando|America/New_York|Estados Unidos
Chicago|America/Chicago|Estados Unidos;Houston|America/Chicago|Estados Unidos;Dallas|America/Chicago|Estados Unidos
Denver|America/Denver|Estados Unidos;Phoenix|America/Phoenix|Estados Unidos
Los Angeles|America/Los_Angeles|Estados Unidos;São Francisco|America/Los_Angeles|Estados Unidos
Seattle|America/Los_Angeles|Estados Unidos;Las Vegas|America/Los_Angeles|Estados Unidos
Cupertino|America/Los_Angeles|Estados Unidos;Anchorage|America/Anchorage|Estados Unidos
Honolulu|Pacific/Honolulu|Estados Unidos;Toronto|America/Toronto|Canadá;Montreal|America/Toronto|Canadá
Vancouver|America/Vancouver|Canadá;Cidade do México|America/Mexico_City|México;Cancún|America/Cancun|México
Havana|America/Havana|Cuba;Panamá|America/Panama|Panamá;Bogotá|America/Bogota|Colômbia
Caracas|America/Caracas|Venezuela;Lima|America/Lima|Peru;Quito|America/Guayaquil|Equador
La Paz|America/La_Paz|Bolívia;Santiago|America/Santiago|Chile;Buenos Aires|America/Argentina/Buenos_Aires|Argentina
Montevidéu|America/Montevideo|Uruguai;Assunção|America/Asuncion|Paraguai
Luanda|Africa/Luanda|Angola;Maputo|Africa/Maputo|Moçambique;Praia|Atlantic/Cape_Verde|Cabo Verde
Bissau|Africa/Bissau|Guiné-Bissau;São Tomé|Africa/Sao_Tome|São Tomé e Príncipe;Díli|Asia/Dili|Timor-Leste
Joanesburgo|Africa/Johannesburg|África do Sul;Cidade do Cabo|Africa/Johannesburg|África do Sul
Cairo|Africa/Cairo|Egito;Lagos|Africa/Lagos|Nigéria;Nairóbi|Africa/Nairobi|Quênia;Casablanca|Africa/Casablanca|Marrocos
Dubai|Asia/Dubai|Emirados Árabes;Abu Dhabi|Asia/Dubai|Emirados Árabes;Doha|Asia/Qatar|Catar
Riad|Asia/Riyadh|Arábia Saudita;Jerusalém|Asia/Jerusalem|Israel;Tel Aviv|Asia/Jerusalem|Israel
Teerã|Asia/Tehran|Irã;Carachi|Asia/Karachi|Paquistão;Nova Délhi|Asia/Kolkata|Índia;Mumbai|Asia/Kolkata|Índia
Bangalore|Asia/Kolkata|Índia;Catmandu|Asia/Kathmandu|Nepal;Daca|Asia/Dhaka|Bangladesh
Bangkok|Asia/Bangkok|Tailândia;Hanói|Asia/Bangkok|Vietnã;Jacarta|Asia/Jakarta|Indonésia
Singapura|Asia/Singapore|Singapura;Kuala Lumpur|Asia/Kuala_Lumpur|Malásia;Manila|Asia/Manila|Filipinas
Hong Kong|Asia/Hong_Kong|China;Macau|Asia/Macau|China;Pequim|Asia/Shanghai|China;Xangai|Asia/Shanghai|China
Taipé|Asia/Taipei|Taiwan;Seul|Asia/Seoul|Coreia do Sul;Tóquio|Asia/Tokyo|Japão;Osaka|Asia/Tokyo|Japão
Sydney|Australia/Sydney|Austrália;Melbourne|Australia/Melbourne|Austrália;Brisbane|Australia/Brisbane|Austrália
Perth|Australia/Perth|Austrália;Adelaide|Australia/Adelaide|Austrália;Auckland|Pacific/Auckland|Nova Zelândia
UTC|UTC|Tempo Universal
"""
CIDADES = []
for _l in _TABELA.strip().splitlines():
    for _c in _l.split(';'):
        n, f, p = _c.split('|')
        CIDADES.append({'nome': n, 'fuso': f, 'pais': p})
CIDADES_PADRAO = [{'nome': 'São Paulo', 'fuso': 'America/Sao_Paulo'}, {'nome': 'Lisboa', 'fuso': 'Europe/Lisbon'},
                  {'nome': 'Nova York', 'fuso': 'America/New_York'}, {'nome': 'Tóquio', 'fuso': 'Asia/Tokyo'}]
_fusos = None


def fusos():
    global _fusos
    if _fusos is None:
        try:
            from zoneinfo import available_timezones
            _fusos = sorted(z for z in available_timezones() if '/' in z and not z.startswith(('Etc/', 'SystemV/')))
        except Exception:
            _fusos = []
    return _fusos


def buscar_cidades(texto, limite=30):
    """Cidades em português primeiro (começa com > contém), depois os fusos da base cujo nome bate."""
    t = sem_acento(texto)
    if not t:
        return [dict(c) for c in CIDADES[:limite]]
    comeca, contem, vistos = [], [], set()
    for c in CIDADES:
        n = sem_acento(c['nome'])
        if n.startswith(t):
            comeca.append(dict(c))
        elif t in n or t in sem_acento(c['pais']):
            contem.append(dict(c))
    r = comeca + contem
    vistos = {(c['nome'], c['fuso']) for c in r}
    for z in fusos():
        cidade = z.rsplit('/', 1)[-1].replace('_', ' ')
        if t in sem_acento(cidade) or t == sem_acento(z):
            if not any(c['fuso'] == z for c in r):
                k = (cidade, z)
                if k not in vistos:
                    vistos.add(k)
                    r.append({'nome': cidade, 'fuso': z, 'pais': z.split('/')[0].replace('_', ' ')})
    return r[:limite]


def hora_em(fuso, agora=None):
    from zoneinfo import ZoneInfo
    agora = agora or datetime.now(timezone.utc)
    return agora.astimezone(ZoneInfo(fuso))


def diferenca(fuso, agora=None, local=None):
    """('Hoje'|'Amanhã'|'Ontem', horas em relação ao fuso local)."""
    agora = agora or datetime.now(timezone.utc)
    aqui = agora.astimezone(local) if local else agora.astimezone()
    la = hora_em(fuso, agora)
    horas = (la.utcoffset() - aqui.utcoffset()).total_seconds() / 3600
    dias = (la.date() - aqui.date()).days
    return {0: 'Hoje', 1: 'Amanhã', -1: 'Ontem'}.get(dias, 'Hoje'), horas


def texto_diferenca(dia, horas):
    if not horas:
        return f'{dia}, mesmo horário'
    n = f'{abs(horas):g}'.replace('.', ',')
    return f'{dia}, {"+" if horas > 0 else "−"}{n} h'


def eh_dia(t):
    return 6 <= t.hour < 18


def ler_cidades():
    """Lista do Relógio Mundial. Sem arquivo: as da Central de Notificações (se houver) ou as padrão."""
    c = _ler('cidades.json', None)
    if isinstance(c, list):
        return [x for x in c if isinstance(x, dict) and x.get('fuso')]
    base = os.environ.get('MACBOOK_NOTIF_CONFIG') or os.path.expanduser('~/.config/macbook-notificacoes')
    try:
        with open(os.path.join(base, 'config.json'), encoding='utf-8') as f:
            n = json.load(f).get('cidades')
        if isinstance(n, list) and n:
            return [{'nome': x['nome'], 'fuso': x['fuso']} for x in n if isinstance(x, dict) and x.get('fuso')]
    except (OSError, ValueError, KeyError, AttributeError):
        pass
    return [dict(c) for c in CIDADES_PADRAO]


def gravar_cidades(lista):
    _gravar('cidades.json', [{'nome': c['nome'], 'fuso': c['fuso']} for c in lista])


# ---------------------------------------------------------------- alarmes
def novo_alarme(hora=7, minuto=0, rotulo='Alarme', dias=None, som=None, adiar=True):
    som = som or som_padrao()
    return {'id': uuid.uuid4().hex[:10], 'hora': int(hora), 'minuto': int(minuto), 'rotulo': rotulo,
            'dias': sorted(set(dias or [])), 'som': som, 'adiar': bool(adiar), 'ligado': True, 'adiado_ate': None}


def ler_alarmes():
    a = _ler('alarmes.json', [])
    return [x for x in a if isinstance(x, dict) and 'hora' in x] if isinstance(a, list) else []


def gravar_alarmes(lista):
    _gravar('alarmes.json', lista)


def texto_dias(dias):
    d = sorted(set(dias or []))
    if not d:
        return ''
    if d == list(range(7)):
        return 'Todos os dias'
    if d == [0, 1, 2, 3, 4]:
        return 'Dias de semana'
    if d == [5, 6]:
        return 'Fins de semana'
    if len(d) == 1:
        return 'Toda ' + DIAS_LONGOS[d[0]] if d[0] < 5 else 'Todo ' + DIAS_LONGOS[d[0]]
    return ', '.join(DIAS[i] for i in d)


def proximo_disparo(a, depois_de):
    """Primeiro horário do alarme estritamente depois de `depois_de` (datetime local ingênuo)."""
    base = depois_de.replace(second=0, microsecond=0)
    for k in range(0, 8):
        dia = (base + timedelta(days=k)).date()
        t = datetime(dia.year, dia.month, dia.day, a['hora'], a['minuto'])
        if t <= depois_de:
            continue
        if a.get('dias') and dia.weekday() not in a['dias']:
            continue
        return t
    return None


def texto_falta(t, agora):
    s = int((t - agora).total_seconds() + 59) // 60
    h, m = divmod(s, 60)
    if h >= 24:
        return f'em {h // 24} d {h % 24} h'
    if h:
        return f'em {h} h {m} min' if m else f'em {h} h'
    return f'em {m} min'


class Agendador:
    """Decide os disparos. `agora()` é injetável; `tocar(alarme, tipo)` com tipo 'alarme'|'timer'."""

    def __init__(self, tocar, agora=None):
        self.tocar = tocar
        self.agora = agora or datetime.now
        self.ultima = self.agora() - timedelta(seconds=61)

    def verificar(self, teto=60):
        agora = self.agora()
        alarmes = ler_alarmes()
        mudou = False
        for a in alarmes:
            if not a.get('ligado'):
                continue
            adiado = a.get('adiado_ate')
            if adiado:
                t = datetime.fromtimestamp(adiado)
                if self.ultima < t <= agora:
                    a['adiado_ate'] = None
                    mudou = True
                    self.tocar(a, 'alarme')
                    continue
                if t <= self.ultima:
                    a['adiado_ate'] = None
                    mudou = True
            t = proximo_disparo(a, self.ultima)
            if t and t <= agora:
                if agora - t <= ATRASO_MAX:
                    self.tocar(a, 'alarme')
                if not a.get('dias'):
                    a['ligado'] = False           # alarme sem repetição desliga depois de tocar
                    mudou = True
        if mudou:
            gravar_alarmes(alarmes)
        # timer do app: toca aqui só se o app não tocou (ele apaga o arquivo); 2 s de folga
        tm = ler_timer()
        if tm and tm.get('fim') and not tm.get('pausado'):
            fim = datetime.fromtimestamp(tm['fim'])
            if fim + timedelta(seconds=2) <= agora:
                limpar_timer()
                if agora - fim <= ATRASO_MAX:
                    self.tocar({'rotulo': tm.get('rotulo') or 'Timer', 'som': tm.get('som', 'Cristal'),
                                'adiar': False, 'id': 'timer'}, 'timer')
        self.ultima = agora
        return self.espera(teto)

    def proximo(self):
        agora = self.agora()
        ts = []
        for a in ler_alarmes():
            if not a.get('ligado'):
                continue
            t = proximo_disparo(a, agora)
            if t:
                ts.append(t)
            if a.get('adiado_ate'):
                ts.append(datetime.fromtimestamp(a['adiado_ate']))
        tm = ler_timer()
        if tm and tm.get('fim') and not tm.get('pausado'):
            ts.append(datetime.fromtimestamp(tm['fim']) + timedelta(seconds=2))
        ts = [t for t in ts if t > agora]
        return min(ts) if ts else None

    def espera(self, teto=60):
        p = self.proximo()
        if p is None:
            return teto
        return max(1, min(teto, int((p - self.agora()).total_seconds()) + 1))


def adiar(ident, agora=None, minutos=ADIAR_MIN):
    agora = agora or datetime.now()
    lista = ler_alarmes()
    for a in lista:
        if a['id'] == ident:
            a['adiado_ate'] = (agora + timedelta(minutes=minutos)).timestamp()
            a['ligado'] = True
    gravar_alarmes(lista)


# ---------------------------------------------------------------- timer persistido
def ler_timer():
    t = _ler('timer.json', None)
    return t if isinstance(t, dict) else None


def gravar_timer(fim, rotulo='Timer', som='Cristal', pausado=False, restante=None, total=None):
    _gravar('timer.json', {'fim': fim, 'rotulo': rotulo, 'som': som, 'pausado': pausado, 'restante': restante,
                           'total': total})


def limpar_timer():
    try:
        os.remove(os.path.join(dir_dados(), 'timer.json'))
    except OSError:
        pass


# ---------------------------------------------------------------- cronômetro e timer
class Cronometro:
    def __init__(self, relogio=None):
        self.relogio = relogio or _time.monotonic
        self.zerar()

    def zerar(self):
        self.acumulado, self.inicio, self.voltas = 0.0, None, []
        self._volta_base = 0.0

    @property
    def rodando(self):
        return self.inicio is not None

    def tempo(self):
        return self.acumulado + (self.relogio() - self.inicio if self.inicio is not None else 0.0)

    def iniciar(self):
        if self.inicio is None:
            self.inicio = self.relogio()

    def parar(self):
        if self.inicio is not None:
            self.acumulado += self.relogio() - self.inicio
            self.inicio = None

    def volta(self):
        """Fecha a volta atual; devolve a duração dela."""
        t = self.tempo()
        d = t - self._volta_base
        self._volta_base = t
        self.voltas.append(d)
        return d

    def volta_atual(self):
        return self.tempo() - self._volta_base

    def melhor_pior(self):
        """Índices da volta mais rápida e da mais lenta (só com 2 ou mais voltas fechadas)."""
        if len(self.voltas) < 2:
            return None, None
        v = self.voltas
        return v.index(min(v)), v.index(max(v))


def fmt_cronometro(seg):
    cs = int(round(seg * 100))
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    if m >= 60:
        h, m = divmod(m, 60)
        return f'{h}:{m:02d}:{s:02d},{cs:02d}'
    return f'{m:02d}:{s:02d},{cs:02d}'


def fmt_timer(seg):
    s = int(math.ceil(max(0.0, seg) - 1e-6))
    h, r = divmod(s, 3600)
    m, s = divmod(r, 60)
    return f'{h}:{m:02d}:{s:02d}' if h else f'{m:02d}:{s:02d}'


class Timer:
    def __init__(self, relogio=None):
        self.relogio = relogio or _time.time
        self.total = 0.0
        self.fim = None            # epoch quando rodando
        self.restante_pausa = None

    @property
    def ativo(self):
        return self.fim is not None or self.restante_pausa is not None

    @property
    def pausado(self):
        return self.restante_pausa is not None

    def iniciar(self, segundos):
        self.total = float(segundos)
        self.fim = self.relogio() + self.total
        self.restante_pausa = None

    def restante(self):
        if self.restante_pausa is not None:
            return self.restante_pausa
        if self.fim is None:
            return 0.0
        return max(0.0, self.fim - self.relogio())

    def fracao(self):
        return self.restante() / self.total if self.total else 0.0

    def pausar(self):
        if self.fim is not None:
            self.restante_pausa = self.restante()
            self.fim = None

    def retomar(self):
        if self.restante_pausa is not None:
            self.fim = self.relogio() + self.restante_pausa
            self.restante_pausa = None

    def cancelar(self):
        self.fim, self.restante_pausa, self.total = None, None, 0.0

    def terminou(self):
        return self.fim is not None and self.relogio() >= self.fim


# ---------------------------------------------------------------- sons
# Notas (Hz) e duração de cada som próprio; síntese de sino (parciais com decaimento).
SONS = {
    'Sinos': [(0.00, 1046.5), (0.18, 1318.5), (0.36, 1568.0), (0.80, 1046.5), (0.98, 1318.5), (1.16, 1568.0)],
    'Cristal': [(0.00, 1760.0), (0.12, 2093.0), (0.24, 2637.0)],
    'Pulso': [(0.00, 880.0), (0.16, 880.0), (0.32, 880.0), (0.70, 880.0), (0.86, 880.0), (1.02, 880.0)],
    'Brisa': [(0.00, 659.3), (0.30, 784.0), (0.60, 987.8), (0.90, 1174.7)],
    'Aurora': [(0.00, 523.3), (0.25, 659.3), (0.50, 784.0), (0.75, 1046.5), (1.00, 1318.5)],
}
SOM_SISTEMA = next((f for f in ('/usr/local/share/sounds/pomar/stereo/alarm-clock-elapsed.oga',
                                 '/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga')
                    if os.path.exists(f)), '/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga')


def sons_marca():
    """{nome visível: arquivo} dos toques da marca ativa (marca/<pacote>/sons/alarmes), na ordem da marca.
    Os nomes dos sons próprios acima (SONS) têm preferência."""
    if _som is None or os.environ.get('POMAR_RELOGIO_SEM_MARCA'):
        return {}
    r = {}
    try:
        for a in _som.alarmes():
            f = _som.arquivo('alarme:' + a['id'])
            if f and a['nome'] not in SONS:
                r[a['nome']] = str(f)
    except (OSError, KeyError, TypeError):
        return {}
    return r


def som_padrao():
    """Toque dos alarmes novos: o padrão da marca (como o Radar do macOS), ou Sinos."""
    if _som is not None and not os.environ.get('POMAR_RELOGIO_SEM_MARCA'):
        try:
            p = _som.alarme_padrao()
            for a in _som.alarmes():
                if a['id'] == p and a['nome'] in sons_marca():
                    return a['nome']
        except (OSError, KeyError, TypeError):
            pass
    return 'Sinos'


def dir_sons():
    for d in (os.environ.get('POMAR_RELOGIO_SONS'), '/usr/local/share/pomar/relogio/sons'):
        if d and os.path.isdir(d):
            return d
    base = os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache')
    d = os.path.join(base, 'pomar', 'relogio', 'sons')
    os.makedirs(d, exist_ok=True)
    return d


def nomes_sons():
    n = list(sons_marca()) + list(SONS)
    if os.path.isfile(SOM_SISTEMA):
        n.append('Sistema')
    return n


def gerar_som(nome, caminho, taxa=22050):
    notas = SONS[nome]
    dur = notas[-1][0] + 1.4
    n = int(dur * taxa)
    buf = [0.0] * n
    pulso = nome == 'Pulso'
    for t0, f in notas:
        i0 = int(t0 * taxa)
        comp = int((0.14 if pulso else 1.4) * taxa)
        for k in range(min(comp, n - i0)):
            t = k / taxa
            env = math.exp(-t * (18 if pulso else 3.2)) * min(1.0, k / (taxa * 0.004))
            v = (math.sin(2 * math.pi * f * t) + 0.35 * math.sin(2 * math.pi * f * 2.0 * t) * math.exp(-t * 6)
                 + 0.12 * math.sin(2 * math.pi * f * 3.01 * t) * math.exp(-t * 9))
            buf[i0 + k] += v * env
    pico = max(1e-9, max(abs(x) for x in buf))
    amostras = array.array('h', (int(x / pico * 0.55 * 32767) for x in buf))
    os.makedirs(os.path.dirname(caminho) or '.', exist_ok=True)
    with wave.open(caminho, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taxa)
        w.writeframes(amostras.tobytes())
    return caminho


def arquivo_som(nome):
    """Caminho do som (gera o WAV se faltar). 'Sistema' = o alarme do tema de sons freedesktop."""
    if nome == 'Sistema' and os.path.isfile(SOM_SISTEMA):
        return SOM_SISTEMA
    if nome not in SONS:
        m = sons_marca()
        if nome in m:
            return m[nome]
    nome = nome if nome in SONS else 'Sinos'
    c = os.path.join(dir_sons(), nome.lower() + '.wav')
    if not os.path.isfile(c):
        try:
            gerar_som(nome, c)
        except OSError:
            base = os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache')
            c = gerar_som(nome, os.path.join(base, 'pomar', 'relogio', 'sons', nome.lower() + '.wav'))
    return c


def comando_tocar(arquivo):
    """O player do sistema: pw-play (PipeWire), paplay ou mpv."""
    for p, args in (('pw-play', []), ('paplay', []), ('mpv', ['--no-video', '--really-quiet'])):
        if shutil.which(p):
            return [p] + args + [arquivo]
    return None


if __name__ == '__main__':          # instalar.sh: gera os sons numa pasta
    import sys
    destino = sys.argv[1] if len(sys.argv) > 1 else dir_sons()
    for s in SONS:
        gerar_som(s, os.path.join(destino, s.lower() + '.wav'))
    print('sons gerados em', destino)
