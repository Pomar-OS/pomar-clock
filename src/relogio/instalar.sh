#!/usr/bin/env bash
# Relógio do Pomar OS (o Relógio do macOS) e o serviço de alarmes. Idempotente.
#   /usr/local/bin/macbook-relogio                                   o app
#   /usr/local/bin/macbook-relogio-alarmes                           o serviço (systemd --user): toca com o app fechado
#   /usr/local/share/pomar/relogio/relogio_dados.py                  os dados (cidades também lidas pela Central)
#   /usr/local/share/pomar/relogio/sons/*.wav                        os sons próprios, gerados aqui (síntese)
#   /usr/local/lib/systemd/user/macbook-relogio-alarmes.service      ligado para todos (systemctl --global)
#   /usr/local/share/applications/macbook-relogio.desktop e o ícone em hicolor
# Os dados de cada usuário ficam em ~/.local/share/pomar/relogio (não são apagados ao remover).
# Uso (root): instalar.sh [usuário]        instalar.sh --remover
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "ERRO: execute como root" >&2; exit 1; }
APPS=/usr/local/share/applications
ICO=/usr/local/share/icons/hicolor/scalable/apps
LIB=/usr/local/share/pomar/relogio
SRV=/usr/local/lib/systemd/user/macbook-relogio-alarmes.service
if [ "${1:-}" = --remover ]; then
  systemctl --global disable macbook-relogio-alarmes.service 2>/dev/null || true
  rm -rf /usr/local/bin/macbook-relogio /usr/local/bin/macbook-relogio-alarmes "$LIB" "$SRV" \
         "$APPS/macbook-relogio.desktop" "$ICO/macbook-relogio.svg"
  update-desktop-database "$APPS" 2>/dev/null || true
  echo "relogio: removido (os dados dos usuários ficam)"; exit 0
fi
install -Dm755 "$AQUI/relogio.py" /usr/local/bin/macbook-relogio
install -Dm755 "$AQUI/alarmes.py" /usr/local/bin/macbook-relogio-alarmes
install -Dm644 "$AQUI/relogio_dados.py" "$LIB/relogio_dados.py"
install -Dm644 "$AQUI/macbook-relogio-alarmes.service" "$SRV"
install -Dm644 "$AQUI/macbook-relogio.desktop" "$APPS/macbook-relogio.desktop"
install -Dm644 "$AQUI/macbook-relogio.svg" "$ICO/macbook-relogio.svg"
install -d "$LIB/sons"
python3 "$LIB/relogio_dados.py" "$LIB/sons" >/dev/null
chmod 644 "$LIB"/sons/*.wav
python3 -m py_compile /usr/local/bin/macbook-relogio /usr/local/bin/macbook-relogio-alarmes "$LIB/relogio_dados.py"
rm -rf /usr/local/bin/__pycache__
systemctl --global enable macbook-relogio-alarmes.service >/dev/null 2>&1 || echo "AVISO: serviço de alarmes não ligado" >&2
gtk-update-icon-cache -q /usr/local/share/icons/hicolor 2>/dev/null || true
update-desktop-database "$APPS" 2>/dev/null || true
echo "relogio: instalado"
