"""Genera le icone di tk-widget: assets/tk-widget.ico (Windows), i PNG per Linux e, con --iconset,
la cartella per il bundle del Mac. Il disegno è lo stesso che si vede nel vassoio."""
import os
import struct
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)

from PySide6.QtCore import QBuffer, QIODevice  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)
from tkwidget.app import icona_vassoio  # noqa: E402

ASSETS = os.path.join(RADICE, "assets")
os.makedirs(ASSETS, exist_ok=True)


def disegno(misura):
    return icona_vassoio(misura).pixmap(misura, misura)


def png(misura):
    riserva = QBuffer()
    riserva.open(QIODevice.OpenModeFlag.WriteOnly)
    disegno(misura).save(riserva, "PNG")
    return bytes(riserva.data())


if "--iconset" in sys.argv:
    cartella = os.path.join(ASSETS, "tk-widget.iconset")
    os.makedirs(cartella, exist_ok=True)
    for base in (16, 32, 128, 256, 512):
        disegno(base).save(os.path.join(cartella, f"icon_{base}x{base}.png"))
        disegno(base * 2).save(os.path.join(cartella, f"icon_{base}x{base}@2x.png"))
else:
    immagini = [(misura, png(misura)) for misura in (16, 32, 48, 64, 128, 256)]
    testa = struct.pack("<HHH", 0, 1, len(immagini))
    inizio = 6 + 16 * len(immagini)
    corpo = b""
    for misura, dati in immagini:
        testa += struct.pack("<BBBBHHII", misura % 256, misura % 256, 0, 0, 1, 32, len(dati),
                             inizio + len(corpo))
        corpo += dati
    with open(os.path.join(ASSETS, "tk-widget.ico"), "wb") as fh:
        fh.write(testa + corpo)
    for misura in (128, 256, 512):
        disegno(misura).save(os.path.join(ASSETS, f"tk-widget-{misura}.png"))
print("icone generate")
