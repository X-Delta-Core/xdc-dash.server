#!/usr/bin/env bash
set -euo pipefail

# XDC Control installer / updater.
#   From a checkout:   sudo bash scripts/install.sh
#   Bootstrap:         curl -fsSL https://raw.githubusercontent.com/X-Delta-Core/xdc-dash.server/main/scripts/install.sh | sudo bash
#   Private repo:      curl … | sudo XDC_GITHUB_TOKEN=github_pat_… bash
# Options (env): XDC_REPO, XDC_BRANCH, XDC_GITHUB_TOKEN. No web server is installed or replaced.
[[ $(id -u) -eq 0 ]] || { echo 'Executa com sudo.'; exit 1; }
[[ -d /run/systemd/system ]] || { echo 'A instalação operacional requer Linux com systemd.'; exit 1; }
REPO=${XDC_REPO:-https://github.com/X-Delta-Core/xdc-dash.server.git}
BRANCH=${XDC_BRANCH:-main}
TARGET=/opt/xdc-panel

if command -v apt-get >/dev/null; then
    apt-get update
    apt-get install -y python3 python3-venv python3-pip git curl
elif command -v dnf >/dev/null; then
    dnf install -y python3 python3-pip git curl shadow-utils
elif command -v pacman >/dev/null; then
    pacman -S --needed --noconfirm python python-pip git curl
else
    echo 'Instala Python 3.11+, venv, pip, git e curl e adapta o instalador à distribuição.'
    exit 1
fi
python3 -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ necessário"'

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || echo /nonexistent)
if [[ -f "$SCRIPT_DIR/../server/app.py" ]]; then
    SOURCE=$(cd -- "$SCRIPT_DIR/.." && pwd)
else
    SOURCE=$(mktemp -d /tmp/xdc-src.XXXXXX)
    trap 'rm -rf "$SOURCE"' EXIT
    echo "A obter $REPO@$BRANCH…"
    if [[ -n "${XDC_GITHUB_TOKEN:-}" ]]; then
        AUTH=$(printf 'x-access-token:%s' "$XDC_GITHUB_TOKEN" | base64 -w0)
        GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.https://github.com/.extraheader GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $AUTH" \
            git clone --depth 1 --branch "$BRANCH" -- "$REPO" "$SOURCE"
    else
        git clone --depth 1 --branch "$BRANCH" -- "$REPO" "$SOURCE"
    fi
fi
[[ "$SOURCE" != "$TARGET" ]] || { echo 'Executa a instalação a partir de outro checkout.'; exit 1; }
COMMIT=$(git -C "$SOURCE" rev-parse HEAD 2>/dev/null || true)

install -d -m 755 "$TARGET" /srv/xdc /srv/xdc/sites /srv/xdc/www /var/www/xdc-acme
install -d -m 711 /srv/xdc/apis
install -d -m 700 /var/lib/xdc-panel /etc/xdc-panel
if [[ -f "$TARGET/server/app.py" ]]; then
    install -d -m 700 /var/lib/xdc-panel/panel-backups
    tar -czf "/var/lib/xdc-panel/panel-backups/$(date +%Y%m%d-%H%M%S)-$(cut -c1-12 "$TARGET/.xdc-commit" 2>/dev/null || echo manual).tar.gz" \
        -C "$TARGET" $(cd "$TARGET" && ls -d server web scripts requirements.txt README.md docs .xdc-commit 2>/dev/null)
fi
for item in server web scripts docs; do
    [[ -d "$SOURCE/$item" ]] || continue
    rm -rf "$TARGET/.$item.next"
    cp -r "$SOURCE/$item" "$TARGET/.$item.next"
    rm -rf "$TARGET/$item"
    mv "$TARGET/.$item.next" "$TARGET/$item"
done
cp "$SOURCE/requirements.txt" "$TARGET/requirements.txt"
[[ -f "$SOURCE/README.md" ]] && cp "$SOURCE/README.md" "$TARGET/README.md"
[[ -n "$COMMIT" ]] && echo "$COMMIT" > "$TARGET/.xdc-commit"
python3 -m venv "$TARGET/.venv"
"$TARGET/.venv/bin/python" -m pip install -q -r "$TARGET/requirements.txt"
if [[ ! -f /etc/xdc-panel/panel.env ]]; then
    cat > /etc/xdc-panel/panel.env <<'ENV'
XDC_DATA=/var/lib/xdc-panel
XDC_SITES=/srv/xdc/sites
XDC_APIS=/srv/xdc/apis
XDC_WWW=/srv/xdc/www
XDC_BIND=127.0.0.1
XDC_PORT=8095
XDC_SECURE_COOKIE=0
# XDC_PUBLIC_IPS=203.0.113.10            (se o IP público não for detetado, p.ex. atrás de NAT)
# XDC_BROWSE_ROOTS=/srv:/var/www:/opt     (pastas visíveis no explorador do painel)
# Atrás de HTTPS: XDC_ORIGIN=https://painel.exemplo.pt e XDC_SECURE_COOKIE=1
ENV
    chmod 600 /etc/xdc-panel/panel.env
fi
cp "$TARGET/scripts/xdc-panel.service" /etc/systemd/system/xdc-panel.service
systemctl daemon-reload
systemctl enable xdc-panel
systemctl restart xdc-panel
sleep 2
systemctl is-active --quiet xdc-panel
echo "XDC instalado${COMMIT:+ (commit ${COMMIT:0:12})}. Serviço: xdc-panel. Configuração: /etc/xdc-panel/panel.env"
echo 'Acesso por túnel SSH: ssh -L 8095:127.0.0.1:8095 utilizador@servidor'
[[ -f /var/lib/xdc-panel/setup-token ]] && echo 'Primeira instalação: sudo cat /var/lib/xdc-panel/setup-token'
echo 'Atualizações seguintes: o painel deteta commits novos e propõe a atualização em Definições → Atualizações do painel.'
