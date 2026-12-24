# Integrar: Relógio (app, serviço de alarmes e a lista de cidades da Central)

Tudo do app está em `scripts/remote/arquivos/relogio/`. Fora desta pasta mudei só
`notificacoes/notificacoes.py` e `notificacoes/teste_notificacoes.py` (seção 2). "Relógio" é o nome do próprio
macOS em português: vale para as duas marcas, sem chave no pacote de marca.

## 1. Instalação (75-macos.sh)

Depois de instalar os apps do macOS (antes do bloco "7) Aplica agora na sessão aberta"):

```bash
# Relógio (estilo macOS), os sons próprios (gerados em /usr/local/share/pomar/relogio/sons) e o serviço de
# alarmes (systemd --user, ligado com --global): os alarmes tocam com o app fechado
bash "$ARQ/relogio/instalar.sh" "$DESKTOP_USER" || aviso "Relógio não instalado"
```

No bloco "7) Aplica agora na sessão aberta", depois de `sess systemctl --user daemon-reload || true`:

```bash
  sess systemctl --user restart macbook-relogio-alarmes.service || aviso "Relógio: serviço de alarmes não iniciou"
```

No bloco `--remover`:

```bash
  bash "$ARQ/relogio/instalar.sh" --remover || true
```

Sem pacote novo: toca com `pw-play` (PipeWire, já está), `paplay` ou `mpv`, o primeiro que existir. O som
"Sistema" usa `/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga` (sound-theme-freedesktop) se houver.

## 2. Mudança fora da pasta: notificacoes/ (mínima, testada)

`notificacoes/notificacoes.py`:
- nova `arq_cidades_relogio()` (`~/.local/share/pomar/relogio/cidades.json`, ou `POMAR_RELOGIO_DADOS`);
- `RelogioMundial.cidades()` usa essa lista quando o arquivo existe; senão, `config.json` → `cidades` como antes;
- `Painel.definir_cidades()` também grava nela (só se ela existir), e o diálogo mostra as cidades em uso.
O Relógio, sem `cidades.json`, começa com as cidades da Central; ao gravar, cria o arquivo e as duas ficam iguais.

`teste_notificacoes.py`: caso novo `relogio_mundial_usa_a_lista_do_app_relogio` (servidor 21/22 com a falha
antiga do dbus; VM 22/22).

**Atenção** (não mexi): `widgets-mesa/widgets_mesa.py` (linha ~452) lê `ctx['notif']['cidades']` direto. Para o
widget de mesa seguir a mesma lista, ler antes `~/.local/share/pomar/relogio/cidades.json` (mesmo formato:
lista de `{"nome", "fuso"}`).

## 3. Dock e Colheita (fora desta pasta; não editei)

No Mac o Relógio não fica na Dock. Proposta: só na Colheita, `macos/launchpad.py`, lista `PRIMEIRA`:
`'macbook-relogio.desktop'` depois de `'macbook-calculadora.desktop'`. A Central de Controle/barra poderia abrir
`macbook-relogio --alarmes` num item "Alarmes" (opcional).

## 4. Testes (85-testes.sh)

```bash
teste_app "Relógio"              relogio/teste_relogio.py /usr/local/bin/macbook-relogio
```

Checagens:

```bash
chk "Relógio: serviço de alarmes ativo" "sess systemctl --user is-active --quiet macbook-relogio-alarmes.service"
chk "Relógio: sons gerados"            "test -s /usr/local/share/pomar/relogio/sons/sinos.wav"
```

Capturas:

```bash
  app 48-relogio-mundial         macbook-relogio --mundial
  app 48b-relogio-alarmes        macbook-relogio --alarmes
  app 48c-relogio-cronometro     env POMAR_RELOGIO_DEMO=1 macbook-relogio --cronometro
  app 48d-relogio-timer          env POMAR_RELOGIO_DEMO=1 macbook-relogio --timer
```

## 5. docs/DECISOES.md

| Data | Decisão | Motivo |
|---|---|---|
| 2026-12-24 | Relógio próprio (`macbook-relogio`, PyQt5) com Relógio Mundial, Alarmes, Cronômetro e Timer | O KDE não tem um app assim (o KClock é Kirigami e destoa); o nosso desenha os mostradores (claros de dia, escuros à noite) e busca cidades em português |
| 2026-12-24 | Alarmes por um serviço leve da sessão (`macbook-relogio-alarmes`, systemd --user, só QtCore+QtDBus) | Tocam com o app fechado; dorme até o próximo alarme (máx. 60 s); notificação urgente e residente com Adiar/Parar; o som repete por até 5 min; alarme perdido há mais de 10 min (máquina desligada) não toca |
| 2026-12-24 | Sons próprios gerados por síntese no `instalar.sh` (Sinos, Cristal, Pulso, Brisa, Aurora) | Sem arquivos de terceiros e sem licença a cuidar; o som do tema freedesktop fica como "Sistema" |
| 2026-12-24 | A lista de cidades do Relógio Mundial é uma só (`~/.local/share/pomar/relogio/cidades.json`), também usada pelo widget da Central | Mudar num lugar muda no outro, como no Mac |

## 6. scripts/publicar/apps.py

```python
    dict(repo='pomar-clock', nome='Relógio', en='Clock', pagina='relogio',
         papel='Relógio', papel_en='Clock',
         fontes=['relogio'], bin='macbook-relogio',
         imagens=['relogio-mundial', 'relogio-alarmes', 'relogio-cronometro', 'relogio-timer'],
         resumo='O Relógio do macOS: relógio mundial, alarmes que tocam com o app fechado, cronômetro e timer.',
         resumo_en='The macOS Clock: world clock, alarms that ring with the app closed, stopwatch and timer.',
         itens=['Relógio Mundial com mostradores claros de dia e escuros à noite; busca cidades pelo nome em português',
                'A lista de cidades é a mesma do widget Relógio Mundial da Central de Notificações',
                'Alarmes com dias da semana, rótulo, som e Adiar (9 min); tocam mesmo com o app fechado',
                'Cronômetro com dígitos grandes ou mostrador analógico, voltas e a melhor e a pior volta em cores',
                'Timer com anel que esvazia, atalhos de 1 min a 1 h, a hora de término e som no fim',
                'Sons próprios, gerados no computador (Sinos, Cristal, Pulso, Brisa, Aurora)'],
         itens_en=['World Clock with light faces by day and dark faces at night; search cities by their Portuguese names',
                   'The city list is shared with the World Clock widget in the Notification Center',
                   'Alarms with weekdays, label, sound and Snooze (9 min); they ring even with the app closed',
                   'Stopwatch with big digits or an analog face, laps, and the best and worst laps in color',
                   'Timer with a draining ring, presets from 1 min to 1 h, the end time and a sound at the end',
                   'Own sounds, generated on the computer (Sinos, Cristal, Pulso, Brisa, Aurora)'],
         atalhos=[('⌘1 / ⌘2 / ⌘3 / ⌘4', 'Relógio Mundial / Alarmes / Cronômetro / Timer', 'World Clock / Alarms / Stopwatch / Timer'),
                  ('⌘N', 'novo alarme', 'new alarm'), ('Espaço', 'iniciar / parar o cronômetro', 'start / stop the stopwatch'),
                  ('⌘L', 'volta', 'lap'), ('⌘R', 'zerar', 'reset'),
                  ('⇧⌘A', 'cronômetro analógico ou digital', 'analog or digital stopwatch')]),
```

EQUIVALENCIAS (macOS → Pomar):

| pt | en |
|---|---|
| Relógio → Relógio (`macbook-relogio`) | Clock → Relógio (`macbook-relogio`) |
| Relógio ▸ Relógio Mundial/Alarmes/Cronômetro/Timers → as mesmas abas (⌘1–⌘4) | Clock ▸ World Clock/Alarms/Stopwatch/Timers → the same tabs (⌘1–⌘4) |
| Central de Notificações ▸ widget Relógio Mundial → mesma lista de cidades do Relógio | Notification Center ▸ World Clock widget → same city list as Relógio |
| Siri/Spotlight "alarme às 7" → não há; ⌘N no Relógio | Siri/Spotlight "alarm at 7" → none; ⌘N in Relógio |
