#!/usr/bin/env bash
# Setur nýja titla (verkfaeri/titlar.py) í nginx á VPS. Má keyra eins oft og vill, t.d. mánaðarlega með sitemap.
# Tekur afrit fyrst, prófar með nginx -t og setur allt í fyrra horf ef eitthvað er að.
#   ssh -t vps 'cd ~/web/newibud && bash verkfaeri/setja_titla.sh'
set -euo pipefail
cd "$(dirname "$0")/.."
ETC=${ETC:-/etc/nginx} SUDO=${SUDO-sudo} NGINX=${NGINX:-nginx} ENDURHLADA=${ENDURHLADA:-systemctl reload nginx}
SIDA=$ETC/sites-available/sumar
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

python3 verkfaeri/titlar.py "$TMP/titlar"

# Tvær include-línur í stillingu síðunnar (aðeins ef þær vantar). Talningarlínan verður að vera þar fyrir.
python3 - "$SIDA" "$TMP/sumar" <<'P'
import sys
s = open(sys.argv[1], encoding='utf-8').read()
talning = '    include /etc/nginx/snippets/plausible-proxy.conf;\n'
if s.count(talning) != 1:
    sys.exit('HÆTT VIÐ: talningarlínan (plausible-proxy.conf) fannst ekki í stillingunni. Engu var breytt.')
if '/etc/nginx/titlar/maps.conf' not in s:
    s = '# Titlar og lýsingar beint í HTML (verkfaeri/titlar.py)\ninclude /etc/nginx/titlar/maps.conf;\n\n' + s
if '/etc/nginx/titlar/server.conf' not in s:
    s = s.replace(talning, talning + '    include /etc/nginx/titlar/server.conf;\n')
open(sys.argv[2], 'w', encoding='utf-8').write(s)
P

AFRIT=$SIDA.bak-$(date +%F-%H%M%S)
$SUDO cp -p "$SIDA" "$AFRIT"
$SUDO rm -rf "$ETC/titlar.gamalt"
if [ -d "$ETC/titlar" ]; then $SUDO mv "$ETC/titlar" "$ETC/titlar.gamalt"; fi

bakka() {
  $SUDO cp -p "$AFRIT" "$SIDA"
  $SUDO rm -rf "$ETC/titlar"
  if [ -d "$ETC/titlar.gamalt" ]; then $SUDO mv "$ETC/titlar.gamalt" "$ETC/titlar"; fi
  echo "MISTOKST – allt sett í fyrra horf, síðan er óbreytt."
  exit 1
}
trap bakka ERR
$SUDO mkdir -p "$ETC/titlar"
$SUDO cp "$TMP"/titlar/* "$ETC/titlar/"
$SUDO chmod -R a+rX "$ETC/titlar"
$SUDO cp "$TMP/sumar" "$SIDA"
$SUDO $NGINX -t
$SUDO $ENDURHLADA
trap - ERR
echo "TOKST (afrit: $AFRIT)"
