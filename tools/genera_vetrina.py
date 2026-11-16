"""Compone docs/screenshot.png: una scrivania finta con la barra al bordo e due riquadri appoggiati.

Serve al README di GitHub (genera_readme.py la incornicia come finestra). Le immagini dei riquadri le
disegna tk-widget stesso con «--foto», così la vetrina mostra sempre il programma vero.

Uso:  python tools/genera_vetrina.py
"""
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LARGA, ALTA = 1760, 1000


def foto(destinazione, riquadri, larghezza, altezza=0, testata=False):
    """Chiede a tk-widget una fotografia con i riquadri scelti."""
    dati = os.path.join(tempfile.gettempdir(), "tk-widget-vetrina-dati")
    os.makedirs(dati, exist_ok=True)
    with open(os.path.join(dati, "impostazioni.json"), "w", encoding="utf-8") as fh:
        fh.write('{"riquadri": %s, "opacita": 100, "riserva_spazio": false}' %
                 str(riquadri).replace("'", '"'))
    ambiente = dict(os.environ, TKWIDGET_DATA=dati)
    comando = [sys.executable, os.path.join(RADICE, "run.py"), "--foto", destinazione,
               str(larghezza), str(altezza)]
    if not testata:
        comando.append("--senza-testata")
    subprocess.run(comando, check=True, env=ambiente, cwd=RADICE)
    return Image.open(destinazione).convert("RGBA")


def scrivania():
    """Sfondo «notte con aurora», come la barra."""
    fondo = Image.new("RGB", (LARGA, ALTA), (10, 14, 28))
    disegno = ImageDraw.Draw(fondo, "RGBA")
    for centro, colore, raggio in (((330, 180), (139, 92, 246, 70), 620),
                                   ((1500, 760), (34, 211, 238, 55), 680),
                                   ((950, 980), (244, 114, 182, 42), 520)):
        disegno.ellipse((centro[0] - raggio, centro[1] - raggio, centro[0] + raggio, centro[1] + raggio),
                        fill=colore)
    return fondo.filter(ImageFilter.GaussianBlur(160)).convert("RGBA")


def posa(sfondo, pezzo, x, y):
    """Appoggia un riquadro con la sua ombra."""
    ombra = Image.new("RGBA", (pezzo.width + 80, pezzo.height + 80), (0, 0, 0, 0))
    ImageDraw.Draw(ombra).rounded_rectangle((40, 48, pezzo.width + 40, pezzo.height + 44), 22,
                                            fill=(0, 0, 0, 150))
    sfondo.alpha_composite(ombra.filter(ImageFilter.GaussianBlur(22)), (x - 40, y - 40))
    sfondo.alpha_composite(pezzo, (x, y))


def main():
    temp = tempfile.mkdtemp(prefix="tk-widget-vetrina-")
    barra = foto(os.path.join(temp, "barra.png"), ["orologio", "cpu", "memoria", "rete"], 300,
                 testata=True)
    programmi = foto(os.path.join(temp, "programmi.png"), ["processi"], 300)
    dischi = foto(os.path.join(temp, "dischi.png"), ["dischi", "sistema"], 300)

    scena = scrivania()
    posa(scena, barra, LARGA - 300 - 60, 60)
    posa(scena, programmi, 170, 150)
    posa(scena, dischi, 640, 520)

    fuori = os.path.join(RADICE, "docs", "screenshot.png")
    scena.convert("RGB").save(fuori)
    print("scritto", fuori)


if __name__ == "__main__":
    main()
