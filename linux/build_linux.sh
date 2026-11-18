#!/bin/bash
# Crea dist/tk-widget-<versione>-linux-<arch>.AppImage. Da eseguire su Linux (Ubuntu di casa o runner di GitHub).
# Uso: bash linux/build_linux.sh
# Usa al massimo METÀ dei processori (JOBS per cambiarlo). Non installa niente nel sistema.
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
APPIMAGETOOL_VER="1.9.0"
echo "== tk-widget $VERSION per Linux ($ARCH), $JOBS processori"

$PY -m venv .venv-linux
# shellcheck disable=SC1091
source .venv-linux/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet "pyside6-essentials==6.12.*" psutil certifi pyinstaller

mkdir -p dist build
echo "== librerie native dai pacchetti Ubuntu (prese, non installate)"
LIBS="$ROOT/build/linux-libs"
rm -rf "$LIBS" && mkdir -p "$LIBS/libxcb-cursor0"
if (cd "$LIBS/libxcb-cursor0" && apt-get download libxcb-cursor0 >/dev/null 2>&1 && dpkg-deb -x libxcb-cursor0_*.deb x); then
    f="$(find "$LIBS/libxcb-cursor0/x" -name 'libxcb-cursor.so.0.*' -type f | head -n 1)"
    cp "$f" "$LIBS/libxcb-cursor0/libxcb-cursor.so.0"
    cp "$LIBS/libxcb-cursor0/x/usr/share/doc/libxcb-cursor0/copyright" "$LIBS/libxcb-cursor0/copyright" 2>/dev/null || true
    dpkg-deb -f "$LIBS"/libxcb-cursor0/libxcb-cursor0_*.deb Version > "$LIBS/libxcb-cursor0/versione"
    rm -rf "$LIBS/libxcb-cursor0/x" "$LIBS"/libxcb-cursor0/*.deb
    echo "   libxcb-cursor0 $(cat "$LIBS/libxcb-cursor0/versione")"
else
    rm -rf "$LIBS/libxcb-cursor0"
    echo "   ATTENZIONE: libxcb-cursor0 non disponibile (Qt andrà solo con Wayland)"
fi

echo "== programma"
rm -rf build/tk-widget-linux dist/tk-widget
python tools/genera_licenze.py build/licenze --linux
[ -f build/licenze/COPYING-AGPL-3.0.txt ] || { echo "CARTELLA LICENZE NON CREATA"; exit 1; }
pyinstaller --noconfirm --clean --workpath build/tk-widget-linux linux/tk-widget-linux.spec
[ -f dist/tk-widget/_internal/licenze/COPYING-AGPL-3.0.txt ] || { echo "LICENZE NON INCLUSE"; exit 1; }

echo "== AppImage"
APPDIR="build/AppDir"
rm -rf "$APPDIR" && mkdir -p "$APPDIR/usr/lib"
cp -a dist/tk-widget "$APPDIR/usr/lib/tk-widget"
cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/tk-widget/tk-widget" "$@"
EOF
chmod 755 "$APPDIR/AppRun"
cat > "$APPDIR/tk-widget.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=tk-widget
GenericName=Riquadri del computer
Comment=Processore, memoria, dischi e rete in riquadri sul lato dello schermo (TecnikGeek)
Exec=tk-widget %U
Icon=tk-widget
Terminal=false
Categories=System;Monitor;
StartupWMClass=tk-widget
EOF
cp assets/tk-widget-512.png "$APPDIR/tk-widget.png"
ln -sf tk-widget.png "$APPDIR/.DirIcon"

TOOLS="${TK_STRUMENTI_BUILD:-$HOME/.cache/tk-build}"
TOOL="$TOOLS/appimagetool-$APPIMAGETOOL_VER-$ARCH.AppImage"
if [ ! -x "$TOOL" ]; then
    mkdir -p "$TOOLS"
    curl -fsSL -o "$TOOL.part" \
        "https://github.com/AppImage/appimagetool/releases/download/$APPIMAGETOOL_VER/appimagetool-$ARCH.AppImage"
    chmod 755 "$TOOL.part" && mv "$TOOL.part" "$TOOL"
fi
OUT="dist/tk-widget-$VERSION-linux-$ARCH.AppImage"
rm -f "$OUT"
APPIMAGE_EXTRACT_AND_RUN=1 ARCH="$ARCH" "$TOOL" --no-appstream \
    --mksquashfs-opt -processors --mksquashfs-opt "$JOBS" "$APPDIR" "$OUT" > build/appimagetool.log 2>&1 || {
    tail -n 30 build/appimagetool.log; echo "CREAZIONE APPIMAGE FALLITA"; exit 1; }
chmod 755 "$OUT"
echo "== Creato $OUT ($(du -h "$OUT" | cut -f1))"

# le prove dal pacchetto non devono toccare la sessione grafica di chi compila
NOSCHERMO=(env -u WAYLAND_DISPLAY -u DISPLAY XDG_SESSION_TYPE=tty)

echo "== selftest (dal file AppImage: la barra disegnata con le letture vere)"
SHOT="$ROOT/dist/selftest-linux-$ARCH.png"
rm -f "$SHOT"
"${NOSCHERMO[@]}" QT_QPA_PLATFORM=offscreen timeout 120 "$OUT" --foto "$SHOT" 320 1000 --vere \
    > "$ROOT/dist/selftest-linux-$ARCH.txt" 2>&1 || true
[ -s "$SHOT" ] || { echo "SELFTEST FALLITO: il programma non si avvia"; cat "$ROOT/dist/selftest-linux-$ARCH.txt"; exit 1; }
echo "   selftest OK"

if [ "${SKIP_UPDATE_TEST:-0}" != "1" ]; then
    echo "== test aggiornamento automatico"
    WORK="$(mktemp -d)"
    TESTAPP="$WORK/Programmi/tk-widget.AppImage"     # copia «installata» che deve essere sostituita
    mkdir -p "$(dirname "$TESTAPP")"
    cp "$OUT" "$TESTAPP"
    BEFORE="$(stat -c %i "$TESTAPP")"
    COPY="$WORK/tk-widget-nuova.AppImage"
    cp "$OUT" "$COPY"
    SHA="$(sha256sum "$COPY" | cut -d' ' -f1)"
    SIZE="$(stat -c %s "$COPY")"
    MANIFEST="$WORK/tk-widget.json"
    printf '{"version":"99.0.0","notes":["test"],"linux-%s":{"url":"file://%s","sha256":"%s","size":%s}}' \
        "$ARCH" "$COPY" "$SHA" "$SIZE" > "$MANIFEST"
    read -r SEME PUB <<< "$(python mac/firma_aggiornamenti.py prova)"
    TK_FIRMA_SEME_PROVA="$SEME" python mac/firma_aggiornamenti.py firma --slug tk-widget "$MANIFEST"
    export TKWIDGET_DATA="$WORK/dati"
    mkdir -p "$TKWIDGET_DATA"
    # prima la prova contraria: manifest firmato con un'altra chiave = rifiutato
    read -r _ ALTRA <<< "$(python mac/firma_aggiornamenti.py prova)"
    "${NOSCHERMO[@]}" TK_AGGIORNAMENTI_PROVA="$ALTRA" "$TESTAPP" --update-test "file://$MANIFEST" --no-relaunch || true
    grep -q "rifiutato" "$TKWIDGET_DATA/update-test.log" || { cat "$TKWIDGET_DATA/update-test.log"; echo "TEST FIRMA FALLITO: accettato con la chiave sbagliata"; exit 1; }
    "${NOSCHERMO[@]}" TK_AGGIORNAMENTI_PROVA="$PUB" "$TESTAPP" --update-test "file://$MANIFEST" --no-relaunch
    AFTER="$BEFORE"
    for _ in $(seq 1 120); do
        AFTER="$(stat -c %i "$TESTAPP" 2>/dev/null || echo "$BEFORE")"
        [ "$AFTER" != "$BEFORE" ] && break
        sleep 1
    done
    cat "$TKWIDGET_DATA/update-test.log" "$TKWIDGET_DATA/aggiornamento.log" 2>/dev/null || true
    unset TKWIDGET_DATA
    if [ "$AFTER" = "$BEFORE" ] || [ ! -x "$TESTAPP" ] || ! cmp -s "$TESTAPP" "$OUT"; then
        echo "TEST AGGIORNAMENTO FALLITO"
        exit 1
    fi
    rm -rf "$WORK"
    echo "   aggiornamento OK (file AppImage sostituito, firma sbagliata rifiutata)"
fi
echo "== tutto OK: $OUT"
