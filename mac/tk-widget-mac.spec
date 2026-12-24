# -*- mode: python -*-
# PyInstaller: crea "tk-widget.app" per macOS. Uso: pyinstaller --noconfirm --clean mac/tk-widget-mac.spec
import os
import re

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
with open(os.path.join(ROOT, "tkwidget", "__init__.py"), encoding="utf-8") as fh:
    VERSION = re.search(r'VERSION = "(.+)"', fh.read()).group(1)

# cartella «licenze» preparata da tools/genera_licenze.py --mac (vedi build_mac.sh): finisce in Contents/Resources
LICENZE = os.path.join(ROOT, "build", "licenze")
datas = [(os.path.join(ROOT, "assets"), "assets")]
if os.path.isdir(LICENZE):
    datas.append((LICENZE, "licenze"))

a = Analysis(
    [os.path.join(ROOT, "run.py")],
    pathex=[ROOT],
    datas=datas,
    hiddenimports=["certifi", "psutil", "tkwidget.tk_licenza", "tkwidget.tk_aggiornamento", "tkwidget.prova",
                   "PySide6.QtNetwork"],
    excludes=["tkinter", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtWebEngineCore", "PySide6.QtMultimedia",
              "PySide6.QtPdf"],
)

# componenti Qt non usati (QtNetwork resta: una sola copia del programma con QLocalServer)
DROP = ("QtQuick", "QtQml", "QtVirtualKeyboard", "QtPdf", "libqpdf", "QtWebEngine", "Qt3D", "QtMultimedia",
        "QtOpenGL")
a.binaries = [b for b in a.binaries if not any(k in b[0] for k in DROP)]
a.datas = [d for d in a.datas if not any(k in d[0] for k in DROP)]

pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="tk-widget", console=False, argv_emulation=False)
coll = COLLECT(exe, a.binaries, a.datas, name="tk-widget")
app = BUNDLE(
    coll,
    name="tk-widget.app",
    icon=os.path.join(ROOT, "assets", "tk-widget.icns"),
    bundle_identifier="com.tecnikgeek.tkwidget",  # interno: non cambiarlo
    version=VERSION,
    info_plist={
        "CFBundleName": "tk-widget",
        "CFBundleDisplayName": "tk-widget",
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION,
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": "12.0",  # controllato da mac/controlla_macos_minimo.py
        "CFBundleDevelopmentRegion": "it",
        "CFBundleLocalizations": ["it"],
        "CFBundleAllowMixedLocalizations": True,
        "NSHumanReadableCopyright": "© 2026 Pietro De Filippis (TecnikGeek) - software libero AGPL-3.0",
        "LSApplicationCategoryType": "public.app-category.utilities",
        # riquadri sul desktop: niente icona nel Dock, si comanda dall'icona nella barra dei menu
        "LSUIElement": True,
    },
)
