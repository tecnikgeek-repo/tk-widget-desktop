#!/bin/bash
# Crea dist/tk-widget-<versione>-<arch>.deb (Ubuntu 22.04+, Debian 12+). Da eseguire su Linux (Ubuntu di casa o runner di GitHub).
# Uso: bash linux/build_linux.sh
# Usa al massimo METÀ dei processori (JOBS per cambiarlo). Per le prove installa il .deb (serve sudo senza password).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export JOBS="${JOBS:-$(( $(nproc) / 2 > 0 ? $(nproc) / 2 : 1 ))}"
if [ -z "${TK_BUILD_LIMITATA:-}" ] && command -v taskset >/dev/null; then
    export TK_BUILD_LIMITATA=1
    exec nice -n 10 taskset -c "0-$(( JOBS - 1 ))" bash "$0" "$@"
fi
ARCH="$(uname -m)"
PY="${PYTHON:-python3}"
VERSION="$($PY -c "import re;print(re.search(r'VERSION = \"(.+)\"', open('tkwidget/__init__.py').read()).group(1))")"
echo "== tk-widget $VERSION per Linux ($ARCH), $JOBS processori"

$PY -m venv .venv-linux
# shellcheck disable=SC1091
source .venv-linux/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet "pyside6-essentials==6.12.*" psutil certifi pyinstaller

mkdir -p dist build
echo "== librerie native dai pacchetti Ubuntu (prese, non installate)"
bash linux/librerie_x11.sh

echo "== programma"
rm -rf build/tk-widget-linux dist/tk-widget
python tools/genera_licenze.py build/licenze --linux
[ -f build/licenze/COPYING-AGPL-3.0.txt ] || { echo "CARTELLA LICENZE NON CREATA"; exit 1; }
pyinstaller --noconfirm --clean --workpath build/tk-widget-linux linux/tk-widget-linux.spec
[ -f dist/tk-widget/_internal/licenze/COPYING-AGPL-3.0.txt ] || { echo "LICENZE NON INCLUSE"; exit 1; }

echo "== pacchetto .deb"
mkdir -p build/deb
cat > build/deb/tk-widget.desktop <<'FINE'
[Desktop Entry]
Type=Application
Name=tk-widget
GenericName=Riquadri del computer
Comment=Processore, memoria, dischi e rete in riquadri sul lato dello schermo (TecnikGeek)
Exec=tk-widget %U
TryExec=/usr/bin/tk-widget
Icon=tk-widget
Terminal=false
Categories=System;Monitor;
Keywords=processore;memoria;dischi;rete;temperatura;sistema;monitor;
StartupWMClass=tk-widget
FINE
OUT="$(bash linux/crea_deb.sh dist/tk-widget tk-widget "$VERSION" build/deb/tk-widget.desktop assets/tk-widget-512.png | tail -n 1)"
[ -f "$OUT" ] || { echo "CREAZIONE DEB FALLITA"; exit 1; }

# le prove partono dal programma installato col .deb (serve sudo senza password: runner di GitHub o Ubuntu di casa)
echo "== installazione del .deb"
sudo -n apt-get install -y -q --allow-downgrades -o DPkg::Lock::Timeout=120 "$OUT" > build/installa-deb.log 2>&1 || {
    tail -n 20 build/installa-deb.log; echo "INSTALLAZIONE DEL DEB FALLITA"; exit 1; }
PROG=/usr/bin/tk-widget

# le prove dal pacchetto non devono toccare la sessione grafica di chi compila
NOSCHERMO=(env -u WAYLAND_DISPLAY -u DISPLAY XDG_SESSION_TYPE=tty)

echo "== selftest (dal programma installato: la barra disegnata con le letture vere)"
SHOT="$ROOT/dist/selftest-linux-$ARCH.png"
rm -f "$SHOT"
"${NOSCHERMO[@]}" QT_QPA_PLATFORM=offscreen timeout 120 "$PROG" --foto "$SHOT" 320 1000 --vere \
    > "$ROOT/dist/selftest-linux-$ARCH.txt" 2>&1 || true
[ -s "$SHOT" ] || { echo "SELFTEST FALLITO: il programma non si avvia"; cat "$ROOT/dist/selftest-linux-$ARCH.txt"; exit 1; }
echo "   selftest OK"

bash linux/prova_x11.sh "$OUT" --foto FOTO 320 1000 --vere

if [ "${SKIP_UPDATE_TEST:-0}" != "1" ]; then
    echo "== test aggiornamento automatico (.deb firmato, installato dal programma)"
    WORK="$(mktemp -d)"
    chmod 755 "$WORK"
    NUOVO="$(DEB_USCITA="$WORK" bash linux/crea_deb.sh dist/tk-widget tk-widget 99.0.0 build/deb/tk-widget.desktop assets/tk-widget-512.png | tail -n 1)"
    SHA="$(sha256sum "$NUOVO" | cut -d' ' -f1)"
    SIZE="$(stat -c %s "$NUOVO")"
    MANIFEST="$WORK/tk-widget.json"
    printf '{"version":"99.0.0","notes":["test"],"linux-deb-%s":{"url":"file://%s","sha256":"%s","size":%s}}' \
        "$ARCH" "$NUOVO" "$SHA" "$SIZE" > "$MANIFEST"
    # aggiornamenti firmati: chiave usa e getta solo per questo test (la vera resta sul PC di Pietro)
    read -r SEME PUB <<< "$(python mac/firma_aggiornamenti.py prova)"
    TK_FIRMA_SEME_PROVA="$SEME" python mac/firma_aggiornamenti.py firma --slug tk-widget "$MANIFEST"
    export TKWIDGET_DATA="$WORK/dati"
    mkdir -p "$TKWIDGET_DATA"
    # prima la prova contraria: manifest firmato con un'altra chiave = rifiutato
    read -r _ ALTRA <<< "$(python mac/firma_aggiornamenti.py prova)"
    "${NOSCHERMO[@]}" TK_AGGIORNAMENTI_PROVA="$ALTRA" "$PROG" --update-test "file://$MANIFEST" --no-relaunch || true
    grep -q "rifiutato" "$TKWIDGET_DATA/update-test.log" || { cat "$TKWIDGET_DATA/update-test.log"; echo "TEST FIRMA FALLITO: accettato con la chiave sbagliata"; exit 1; }
    "${NOSCHERMO[@]}" TK_AGGIORNAMENTI_PROVA="$PUB" TK_DEB_PROVA_SUDO=1 "$PROG" --update-test "file://$MANIFEST" --no-relaunch
    INSTALLATA=""
    for _ in $(seq 1 180); do
        INSTALLATA="$(dpkg-query -W -f='${Version}' tk-widget 2>/dev/null || true)"
        [ "$INSTALLATA" = "99.0.0" ] && grep -q "^fine" "$TKWIDGET_DATA/aggiornamento.log" 2>/dev/null && break
        sleep 1
    done
    cat "$TKWIDGET_DATA/update-test.log" "$TKWIDGET_DATA/aggiornamento.log" 2>/dev/null || true
    unset TKWIDGET_DATA
    [ "$INSTALLATA" = "99.0.0" ] || { echo "TEST AGGIORNAMENTO FALLITO (installata: $INSTALLATA)"; exit 1; }
    sudo -n apt-get install -y -q --allow-downgrades -o DPkg::Lock::Timeout=120 "$OUT" > /dev/null 2>&1
    rm -rf "$WORK"
    echo "   aggiornamento OK (.deb 99.0.0 installato dal programma, firma sbagliata rifiutata)"
fi
# fuori da GitHub (Ubuntu di casa) il pacchetto della prova non resta installato: TK_TIENI_DEB=1 per tenerlo
if [ -z "${GITHUB_ACTIONS:-}" ] && [ "${TK_TIENI_DEB:-0}" != "1" ]; then sudo -n apt-get remove -y -q tk-widget >/dev/null 2>&1 || true; fi
echo "== tutto OK: $OUT"
