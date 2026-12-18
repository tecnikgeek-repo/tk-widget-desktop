"""Palette e pennelli della barra: riquadri scuri, anelli, grafici e barre.

Tutto è disegnato a mano con QPainter (niente emoji e niente immagini): resta nitido a ogni misura
e si adatta al colore del valore (verde quando il computer è tranquillo, rosso quando è sotto sforzo).
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QPainter,
                           QPainterPath, QPen)

from tkwidget.lingua import FAMIGLIE_CINESI

# ------------------------------------------------------------------ colori
NOTTE = QColor(9, 13, 26)
VETRO = QColor(15, 23, 42, 212)
VETRO_ALTO = QColor(30, 41, 59, 170)
BORDO = QColor(255, 255, 255, 26)
BORDO_FORTE = QColor(255, 255, 255, 46)

VIOLA = QColor("#8b5cf6")
VIOLA_C = QColor("#a78bfa")
CIANO = QColor("#22d3ee")
BLU = QColor("#38bdf8")
VERDE = QColor("#34d399")
AMBRA = QColor("#fbbf24")
ROSSO = QColor("#f87171")
ROSA = QColor("#f472b6")

TESTO = QColor("#f1f5f9")
TESTO_2 = QColor("#94a3b8")
TESTO_3 = QColor("#64748b")

FAMIGLIE = ["Segoe UI Variable Display", "Segoe UI"] + FAMIGLIE_CINESI + [
    "Inter", "SF Pro Display", "Helvetica Neue", "Ubuntu", "Noto Sans", "DejaVu Sans"]


def font(px, peso=500, spaziatura=0.0):
    f = QFont()
    f.setFamilies(FAMIGLIE)
    f.setPixelSize(px)
    f.setWeight(QFont.Weight(peso))
    if spaziatura:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spaziatura)
    return f


def colore_carico(percento, acceso=VIOLA):
    """Verde finché è tranquillo, ambra oltre il 70%, rosso oltre l'88%."""
    if percento >= 88:
        return ROSSO
    if percento >= 70:
        return AMBRA
    if percento >= 40:
        return acceso
    return VERDE


def mescola(a, b, t):
    t = max(0.0, min(1.0, t))
    return QColor(int(a.red() + (b.red() - a.red()) * t),
                  int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t),
                  int(a.alpha() + (b.alpha() - a.alpha()) * t))


def chiaro(colore, quanto=0.35):
    return mescola(colore, QColor(255, 255, 255), quanto)


def velato(colore, alfa):
    c = QColor(colore)
    c.setAlpha(alfa)
    return c


# ------------------------------------------------------------------ pannelli
def vetro(p: QPainter, rect: QRectF, raggio=18, tinta=None, forza=1.0):
    """Riquadro scuro a tinta piena con un bordo sottile (`tinta` resta per i pannelli: non colora più il fondo)."""
    percorso = QPainterPath()
    percorso.addRoundedRect(rect, raggio, raggio)

    p.fillPath(percorso, velato(VETRO_ALTO, min(255, int(VETRO_ALTO.alpha() * forza))))

    p.setPen(QPen(BORDO, 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), raggio, raggio)


def titolo(p: QPainter, x, y, testo, tinta):
    """Riga di intestazione del riquadro: pallino colorato + nome in maiuscoletto spaziato."""
    p.setBrush(tinta)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(x + 3, y - 4), 3, 3)
    p.setFont(font(10, 800, 1.4))
    p.setPen(velato(TESTO_2, 235))
    p.drawText(QPointF(x + 13, y), testo.upper())


# ------------------------------------------------------------------ anelli e barre
def anello(p: QPainter, centro: QPointF, raggio, valore, tinta, spessore=9, fondo=36):
    """Anello di avanzamento a tinta piena, aperto in basso come un tachimetro."""
    inizio, arco = 225.0, -270.0
    rect = QRectF(centro.x() - raggio, centro.y() - raggio, raggio * 2, raggio * 2)

    penna = QPen(velato(QColor(255, 255, 255), fondo), spessore)
    penna.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(penna)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(rect, int(inizio * 16), int(arco * 16))

    quota = max(0.0, min(100.0, valore)) / 100.0
    if quota <= 0.004:
        return
    penna = QPen(tinta, spessore)
    penna.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(penna)
    p.drawArc(rect, int(inizio * 16), int(arco * quota * 16))


def barra(p: QPainter, rect: QRectF, valore, tinta, raggio=None, fondo=30):
    """Barretta orizzontale con fondo smorzato e riempimento pieno."""
    raggio = rect.height() / 2 if raggio is None else raggio
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(velato(QColor(255, 255, 255), fondo))
    p.drawRoundedRect(rect, raggio, raggio)
    quota = max(0.0, min(100.0, valore)) / 100.0
    if quota <= 0.002:
        return
    larga = max(rect.height(), rect.width() * quota)
    pieno = QRectF(rect.left(), rect.top(), larga, rect.height())
    p.setBrush(tinta)
    p.drawRoundedRect(pieno, raggio, raggio)


def grafico_in_cache(p: QPainter, proprietario, chiave, marcatore, rect: QRectF, serie):
    """Disegna uno o più andamenti riusando l'immagine già fatta finché i dati non cambiano.
    «serie» = elenco di (valori, tinta, massimo, riempi). Così la barra resta leggera anche con i
    movimenti accesi: le curve si rifanno una volta per lettura, non venti volte al secondo."""
    cache = getattr(proprietario, "_cache_grafici", None)
    if cache is None:
        cache = proprietario._cache_grafici = {}
    rapporto = proprietario.devicePixelRatio()
    misura = (int(rect.width() * rapporto), int(rect.height() * rapporto))
    vecchia = cache.get(chiave)
    if not vecchia or vecchia[0] != marcatore or vecchia[1] != misura:
        from PySide6.QtGui import QPixmap
        lastra = QPixmap(*misura)
        lastra.setDevicePixelRatio(rapporto)
        lastra.fill(QColor(0, 0, 0, 0))
        disegno = QPainter(lastra)
        disegno.setRenderHint(QPainter.RenderHint.Antialiasing)
        dentro = QRectF(0, 0, rect.width(), rect.height())
        griglia(disegno, dentro)
        for valori, tinta, massimo, riempi in serie:
            grafico(disegno, dentro, valori, tinta, massimo, riempi)
        disegno.end()
        cache[chiave] = vecchia = (marcatore, misura, lastra)
    p.drawPixmap(rect.topLeft(), vecchia[2])


def griglia(p: QPainter, rect: QRectF, quante=3):
    """Righe di riferimento appena accennate sotto gli andamenti."""
    penna = QPen(velato(QColor(255, 255, 255), 16), 1)
    penna.setStyle(Qt.PenStyle.DotLine)
    p.setPen(penna)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(1, quante + 1):
        y = rect.bottom() - rect.height() * i / (quante + 1)
        p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
    p.setPen(QPen(velato(QColor(255, 255, 255), 26), 1))
    p.drawLine(QPointF(rect.left(), rect.bottom()), QPointF(rect.right(), rect.bottom()))


def grafico(p: QPainter, rect: QRectF, valori, tinta, massimo=None, riempi=True, spessore=1.6):
    """Andamento degli ultimi minuti: linea morbida con area tenue sotto."""
    if not valori:
        return
    rect = QRectF(rect.left(), rect.top(), rect.width(), rect.height() - 1.5)
    dati = list(valori)[-60:]
    if len(dati) == 1:
        dati = dati * 2
    alto = massimo if massimo else max(dati)
    alto = max(alto, 1e-6) * 1.12
    passo = rect.width() / (len(dati) - 1)

    punti = [QPointF(rect.left() + i * passo,
                     rect.bottom() - min(1.0, v / alto) * rect.height()) for i, v in enumerate(dati)]
    linea = QPainterPath(punti[0])
    for i in range(1, len(punti)):
        a, b = punti[i - 1], punti[i]
        meta = (a.x() + b.x()) / 2
        linea.cubicTo(QPointF(meta, a.y()), QPointF(meta, b.y()), b)

    if riempi:
        sotto = QPainterPath(linea)
        sotto.lineTo(QPointF(rect.right(), rect.bottom()))
        sotto.lineTo(QPointF(rect.left(), rect.bottom()))
        sotto.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(velato(tinta, 38))
        p.drawPath(sotto)

    penna = QPen(velato(chiaro(tinta, 0.25), 235), spessore)
    penna.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(penna)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(linea)


def colonne(p: QPainter, rect: QRectF, valori, tinta, spazio=2.0):
    """Una colonnina per ogni nucleo del processore."""
    if not valori:
        return
    larghezza = (rect.width() - spazio * (len(valori) - 1)) / len(valori)
    p.setPen(Qt.PenStyle.NoPen)
    for i, valore in enumerate(valori):
        x = rect.left() + i * (larghezza + spazio)
        p.setBrush(velato(QColor(255, 255, 255), 26))
        p.drawRoundedRect(QRectF(x, rect.top(), larghezza, rect.height()), 2, 2)
        alta = max(3.5, rect.height() * min(100.0, valore) / 100.0)
        p.setBrush(colore_carico(valore, tinta))
        p.drawRoundedRect(QRectF(x, rect.bottom() - alta, larghezza, alta), 2, 2)


# ------------------------------------------------------------------ testo
def scrivi(p: QPainter, x, y, testo, px=12, peso=500, colore=TESTO, allinea="sx", spaziatura=0.0):
    """Scrive una riga: «sx» parte da x, «dx» finisce in x, «centro» è centrata su x."""
    p.setFont(font(px, peso, spaziatura))
    p.setPen(colore)
    larga = QFontMetrics(p.font()).horizontalAdvance(testo)
    if allinea == "dx":
        x -= larga
    elif allinea == "centro":
        x -= larga / 2
    p.drawText(QPointF(x, y), testo)
    return larga


def accorcia(p: QPainter, testo, px, peso, massimo):
    """Taglia con i puntini un nome troppo lungo per lo spazio disponibile."""
    metrica = QFontMetrics(font(px, peso))
    return metrica.elidedText(testo, Qt.TextElideMode.ElideRight, int(massimo))
