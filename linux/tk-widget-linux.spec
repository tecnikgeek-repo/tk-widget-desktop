# -*- mode: python -*-
# PyInstaller: crea la cartella «dist/tk-widget» per Linux, poi build_linux.sh la mette nell'AppImage.
# Uso: pyinstaller --noconfirm --clean linux/tk-widget-linux.spec
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

# cartella «licenze» preparata da tools/genera_licenze.py --linux (vedi build_linux.sh): finisce in _internal/licenze
LICENZE = os.path.join(ROOT, "build", "licenze")
# libxcb-cursor serve a Qt con X11 e manca in Ubuntu di base (presa con apt-get download, non installata)
LIBS = os.path.join(ROOT, "build", "linux-libs")
extra_bin = []
if os.path.isfile(os.path.join(LIBS, "libxcb-cursor0", "libxcb-cursor.so.0")):
    extra_bin.append((os.path.join(LIBS, "libxcb-cursor0", "libxcb-cursor.so.0"), "."))

datas = [(os.path.join(ROOT, "assets"), "assets")]
if os.path.isdir(LICENZE):
    datas.append((LICENZE, "licenze"))

a = Analysis(
    [os.path.join(ROOT, "run.py")],
    pathex=[ROOT],
    binaries=extra_bin,
    datas=datas,
    hiddenimports=["certifi", "psutil", "tkwidget.tk_licenza", "tkwidget.tk_aggiornamento", "tkwidget.prova",
                   "tkwidget.tk_linux", "PySide6.QtNetwork"],
    excludes=["tkinter", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtWebEngineCore", "PySide6.QtMultimedia",
              "PySide6.QtPdf"],
)

# componenti Qt non usati (QtOpenGL e QtDBus restano: piattaforme xcb/wayland e icona nell'area di notifica)
DROP = ("QtQuick", "QtQml", "QtVirtualKeyboard", "QtPdf", "libqpdf", "QtWebEngine", "Qt3D", "QtMultimedia")
a.binaries = [b for b in a.binaries if not any(k in b[0] for k in DROP)]
a.datas = [d for d in a.datas if not any(k in d[0] for k in DROP)]

pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="tk-widget", console=False, strip=False)
coll = COLLECT(exe, a.binaries, a.datas, name="tk-widget")
