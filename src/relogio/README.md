# Relógio

O app Relógio do macOS (Ventura em diante), feito para o Pomar OS (PyQt5). Binários: `macbook-relogio` (o app) e
`macbook-relogio-alarmes` (o serviço de alarmes da sessão).

## O que tem
- **Relógio Mundial (⌘1)**: cartões com o mostrador analógico (branco de dia, preto à noite, ponteiro de segundos
  laranja), a cidade, "Hoje, +3 h" / "Amanhã, +14 h" e a hora digital. **+** busca cidades em português (cerca de
  170 com o nome em português, mais todos os fusos da base: "Tóquio", "japão", "fiji", "Europe/Paris").
  **Editar** mostra o − para remover; botão direito move e remove. A lista é a mesma do widget Relógio Mundial da
  Central de Notificações.
- **Alarmes (⌘2)**: lista com a hora grande, rótulo e repetição ("Dias de semana", "Fins de semana", "Todo domingo"),
  chave verde para ligar; "Próximo alarme em 7 h 12 min". **+** (⌘N) ou duplo clique abre o editor: hora,
  dias (S T Q Q S S D), rótulo, som (com prévia) e Adiar (9 min). Alarme sem repetição desliga depois de tocar.
- **Cronômetro (⌘3)**: dígitos grandes que não "dançam" ou mostrador analógico (⇧⌘A ou clique no mostrador),
  Iniciar/Parar (Espaço), Volta (⌘L), Zerar (⌘R); a melhor volta em verde e a pior em vermelho.
- **Timer (⌘4)**: horas, minutos e segundos (roda do mouse, clique em cima/embaixo, setas ou dígitos) ou os
  atalhos 1, 3, 5, 10, 15, 30 min e 1 h; rótulo e som; anel laranja que esvazia, a hora de término (🔔 11:23),
  Pausar/Retomar e Cancelar. No fim toca o som em repetição até "Parar" e traz a janela para a frente.
- **Os alarmes tocam com o app fechado**: o `macbook-relogio-alarmes` (systemd --user, ligado para todos) dorme até o
  próximo alarme (no máximo 60 s), acorda quando os arquivos mudam e, na hora, notifica (urgente, residente) com
  **Adiar** e **Parar** e toca o som em repetição pelo player do sistema (`pw-play`, `paplay` ou `mpv`) por até
  5 min. Fechar a notificação também para o som. Alarme perdido há mais de 10 min (computador desligado) não toca.
  Ele também toca o fim do Timer se o app estiver fechado (o app grava `timer.json`).
- **Sons próprios** (Sinos, Cristal, Pulso, Brisa, Aurora), gerados por síntese no `instalar.sh` (WAV curtos e
  suaves), e o "Sistema" (alarm-clock-elapsed do tema freedesktop) quando existe.
- Claro/escuro seguem `~/.config/macbook-aparencia` na hora.

## Dados
`~/.local/share/pomar/relogio/`: `cidades.json` (o Relógio Mundial; sem ele, vale a lista da Central),
`alarmes.json` e `timer.json` (timer em andamento).

## Arquivos
- `relogio.py` → `/usr/local/bin/macbook-relogio`; `alarmes.py` → `/usr/local/bin/macbook-relogio-alarmes`
- `relogio_dados.py` → `/usr/local/share/pomar/relogio/` (cidades, alarmes, agendador, cronômetro, timer, sons)
- `/usr/local/share/pomar/relogio/sons/*.wav` (gerados: `python3 relogio_dados.py <pasta>`)
- `macbook-relogio.desktop`, `macbook-relogio.svg`, `macbook-relogio-alarmes.service`, `instalar.sh`
- `teste_relogio.py`: `python3 teste_relogio.py [/usr/local/bin/macbook-relogio]` (offscreen, relógio falso)

Opções: `--mundial`, `--alarmes`, `--cronometro`, `--timer`, `--analogico`, `--novo-alarme`, `--nova-cidade`,
`--version`. `POMAR_RELOGIO_DEMO=1` liga um cronômetro e um timer de exemplo (só para as capturas).
