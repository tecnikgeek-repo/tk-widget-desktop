#!/bin/bash
# Crea dist/tk-widget-<versione>-mac-<arch>.dmg. Da eseguire su un Mac (o sul runner macOS di GitHub).
# Uso: bash mac/build_mac.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
ARCH="$(uname -m)"
PY="${PYTHON:-python3}"
VERSION="$($PY -c "import re;print(re.search(r'VERSION = \"(.+)\"', open('tkwidget/__init__.py').read()).group(1))")"
echo "== tk-widget $VERSION per macOS ($ARCH)"

$PY -m venv .venv-mac
# shellcheck disable=SC1091
source .venv-mac/bin/activate
python -m pip install --quiet --upgrade pip
# Qt 6.11: gira da macOS 13 (la 6.12 vuole macOS 14 e sui Mac più vecchi non si avviava)
python -m pip install --quiet "pyside6-essentials==6.9.3" psutil certifi pyinstaller

echo "== icona"
python tools/genera_icona.py --iconset
QT_QPA_PLATFORM=offscreen python mac/margine_icona.py assets/tk-widget.iconset
iconutil -c icns assets/tk-widget.iconset -o assets/tk-widget.icns
rm -rf assets/tk-widget.iconset

echo "== app"
rm -rf build dist
# testi delle licenze (AGPL + componenti inclusi + COMPONENTI.txt): lo spec li mette in Contents/Resources/licenze
python tools/genera_licenze.py build/licenze --mac
[ -f build/licenze/COPYING-AGPL-3.0.txt ] || { echo "CARTELLA LICENZE NON CREATA"; exit 1; }
pyinstaller --noconfirm --clean mac/tk-widget-mac.spec
[ -f "dist/tk-widget.app/Contents/Resources/licenze/COPYING-AGPL-3.0.txt" ] || { echo "LICENZE NON INCLUSE NELL'APP"; exit 1; }
APP="dist/tk-widget.app"
# firma stabile col nostro certificato (segreto MAC_CERT_P12 su GitHub), altrimenti ad-hoc
# Qt 6.9 e non più nuovo: è l'ultimo che va su macOS 12 (dal 6.10 serve macOS 13)
python mac/controlla_macos_minimo.py "$APP"
FIRMATO=0
if [ -n "${MAC_CERT_P12:-}" ]; then
    KC="$HOME/tk-firma.keychain-db"
    security delete-keychain "$KC" 2>/dev/null || true
    security create-keychain -p tk "$KC"
    security set-keychain-settings -lut 3600 "$KC"
    security unlock-keychain -p tk "$KC"
    printf '%s' "$MAC_CERT_P12" | base64 --decode > "$HOME/tk-firma.p12"
    if security import "$HOME/tk-firma.p12" -k "$KC" -P "${MAC_CERT_PASSWORD:-}" -T /usr/bin/codesign \
       && security set-key-partition-list -S apple-tool:,apple:,codesign: -s -k tk "$KC" >/dev/null; then
        security list-keychains -d user -s "$KC" $(security list-keychains -d user | tr -d '"')
        HASH="$(security find-certificate -c 'TecnikGeek Firma App' -Z "$KC" | awk '/SHA-1/{print $NF}')"
        echo "   firma stabile con il certificato $HASH"
        codesign --force --deep --sign "$HASH" --keychain "$KC" "$APP" && FIRMATO=1
    fi
    rm -f "$HOME/tk-firma.p12"
fi
if [ "$FIRMATO" != "1" ]; then
    echo "   firma ad-hoc"
    codesign --force --deep --sign - "$APP"
fi

echo "== selftest (dal bundle: la barra disegnata con le letture vere del Mac)"
SHOT="$ROOT/dist/selftest-$ARCH.png"
QT_QPA_PLATFORM=offscreen "$APP/Contents/MacOS/tk-widget" --foto "$SHOT" 320 1000 --vere \
    > "$ROOT/dist/selftest-$ARCH.txt" 2>&1 || true
[ -s "$SHOT" ] || { echo "SELFTEST FALLITO: il programma non si avvia"; cat "$ROOT/dist/selftest-$ARCH.txt"; exit 1; }
echo "   selftest OK"

echo "== dmg"
STAGE="$(mktemp -d)"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applicazioni"
cp "mac/Come installare tk-widget.pdf" "$STAGE/"  # guida con i passi, da librerie/guida_installa.py ... mac
cp mac/LEGGIMI.txt "$STAGE/Leggimi - primo avvio.txt"
DMG="dist/tk-widget-$VERSION-mac-$ARCH.dmg"
for tentativo in 1 2 3 4; do
    if hdiutil create -volname "tk-widget $VERSION" -srcfolder "$STAGE" -ov -format UDZO "$DMG"; then
        break
    fi
    echo "   hdiutil occupato, riprovo ($tentativo)"
    sleep 6
    [ "$tentativo" = "4" ] && { echo "CREAZIONE DMG FALLITA"; exit 1; }
done
rm -rf "$STAGE"
echo "== Creato $DMG ($(du -h "$DMG" | cut -f1))"

if [ "${SKIP_UPDATE_TEST:-0}" != "1" ]; then
    echo "== test aggiornamento automatico"
    TESTAPP="$HOME/Applications/tk-widget.app"
    mkdir -p "$HOME/Applications"
    rm -rf "$TESTAPP"
    cp -R "$APP" "$TESTAPP"
    BEFORE="$(stat -f %i "$TESTAPP/Contents/Info.plist")"
    COPY="$(mktemp -d)/tk-widget-test.dmg"
    cp "$DMG" "$COPY"
    SHA="$(shasum -a 256 "$COPY" | cut -d' ' -f1)"
    SIZE="$(stat -f %z "$COPY")"
    MANIFEST="$(mktemp -d)/tk-widget.json"
    printf '{"version":"99.0.0","notes":["test"],"mac-%s":{"url":"file://%s","sha256":"%s","size":%s}}' "$ARCH" "$COPY" "$SHA" "$SIZE" > "$MANIFEST"
    # aggiornamenti firmati: chiave usa e getta solo per questo test (la vera resta sul PC di Pietro)
    read -r SEME PUB <<< "$(python mac/firma_aggiornamenti.py prova)"
    TK_FIRMA_SEME_PROVA="$SEME" python mac/firma_aggiornamenti.py firma --slug tk-widget "$MANIFEST"
    TK_AGGIORNAMENTI_PROVA="$PUB" "$TESTAPP/Contents/MacOS/tk-widget" --update-test "file://$MANIFEST" --no-relaunch
    AFTER="$BEFORE"
    for _ in $(seq 1 120); do
        if [ -f "$TESTAPP/Contents/Info.plist" ]; then
            AFTER="$(stat -f %i "$TESTAPP/Contents/Info.plist" 2>/dev/null || echo "$BEFORE")"
            [ "$AFTER" != "$BEFORE" ] && break
        fi
        sleep 1
    done
    cat "$HOME/Library/Application Support/tk-widget/update-test.log" \
        "$HOME/Library/Application Support/tk-widget/aggiornamento.log" 2>/dev/null || true
    if [ "$AFTER" = "$BEFORE" ] || [ ! -x "$TESTAPP/Contents/MacOS/tk-widget" ]; then
        echo "TEST AGGIORNAMENTO FALLITO"
        exit 1
    fi
    rm -rf "$TESTAPP"
    echo "   aggiornamento OK (bundle sostituito)"
fi
