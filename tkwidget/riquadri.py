"""I riquadri della barra: orologio, processore, memoria, dischi, rete, programmi e sistema.

Ogni riquadro è una lastra di vetro che si disegna da sola. Riceve lo stato del computer con
«aggiorna» e muove i suoi numeri verso il valore nuovo con «anima»: così le barre e gli anelli
scivolano invece di saltare.
"""
import time

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from tkwidget import grafica as g
from tkwidget.util import durata, misura, numero, velocita

MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]

MARGINE = 12          # spazio tra il bordo della barra e il riquadro
IMBOTTITURA = 14      # spazio interno del riquadro


def avvicina(ora, meta, dt, velocita_=9.0):
    """Si muove verso il valore nuovo un po' per volta (più è lontano, più va veloce).
    La soglia cresce con il valore: con i byte al secondo non avrebbe senso inseguire l'unità."""
    if abs(meta - ora) < max(0.05, abs(meta) * 0.004):
        return meta, False
    return ora + (meta - ora) * min(1.0, dt * velocita_), True


PRESA = 16       # pixel di spostamento oltre i quali il riquadro si stacca dalla barra


class Riquadro(QWidget):
    """Base comune: vetro, titolo, animazione, trascinamento e clic."""
    CHIAVE = ""
    TITOLO = ""
    TINTA = g.VIOLA
    ALTEZZA = 120

    chiesto_impostazioni = Signal()
    stacca_richiesto = Signal(str, object)   # chiave, punto afferrato dentro il riquadro
    attivato = Signal(str)                   # clic secco: apre il pannello del riquadro

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stato = {}
        self.a = {}       # valori mostrati
        self.t = {}       # valori veri
        self.libero = False   # True quando sta in una finestrella sua, fuori dalla barra
        self._giu = None
        self._mosso = False
        self._ultimo = time.monotonic()
        self._lastra = None   # il vetro disegnato una volta sola e poi riusato

    # -- mouse: clic secco = azione, trascinamento = stacca o sposta ----
    def mousePressEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        self._giu = e.globalPosition().toPoint()
        self._dentro = e.position().toPoint()
        self._mosso = False
        if self.libero:
            self.window().trascina_da(self._dentro)

    def mouseMoveEvent(self, e):
        if self._giu is None:
            return
        if (e.globalPosition().toPoint() - self._giu).manhattanLength() > PRESA:
            self._mosso = True
        if self.libero:
            self.window().muovi_a(e.globalPosition().toPoint())
        elif self._mosso:
            dentro = self._dentro
            self._giu = None
            self.stacca_richiesto.emit(self.CHIAVE, dentro)

    def mouseReleaseEvent(self, _e):
        if self.libero:
            self.window().lascia()
        if self._giu is not None and not self._mosso:
            self.attivato.emit(self.CHIAVE)
        self._giu = None

    # -- dati ------------------------------------------------------
    def aggiorna(self, stato):
        self.stato = stato
        self.leggi(stato)
        self.update()

    def leggi(self, stato):
        pass

    def punta(self, chiave, valore):
        self.t[chiave] = float(valore or 0)
        self.a.setdefault(chiave, float(valore or 0))

    def anima(self, dt, acceso=True):
        if not acceso:
            cambiato = self.a != self.t
            self.a = dict(self.t)
            return cambiato
        muove = False
        for chiave, meta in self.t.items():
            nuovo, cambia = avvicina(self.a.get(chiave, meta), meta, dt)
            self.a[chiave] = nuovo
            muove = muove or cambia
        return muove

    def v(self, chiave):
        return self.a.get(chiave, self.t.get(chiave, 0.0))

    # -- disegno ---------------------------------------------------
    def altezza_voluta(self):
        return self.ALTEZZA

    def resizeEvent(self, evento):
        self._lastra = None
        super().resizeEvent(evento)

    def _vetro(self):
        """Il vetro con il titolo non cambia mai: lo si disegna una volta e si riusa."""
        if self._lastra is None or self._lastra.size() != self.size() * self.devicePixelRatio():
            lastra = QPixmap(self.size() * self.devicePixelRatio())
            lastra.setDevicePixelRatio(self.devicePixelRatio())
            lastra.fill(Qt.GlobalColor.transparent)
            p = QPainter(lastra)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            g.vetro(p, rect, 18, self.TINTA)
            if self.TITOLO:
                g.titolo(p, IMBOTTITURA, 24, self.TITOLO, self.TINTA)
            p.end()
            self._lastra = lastra
        return self._lastra

    def paintEvent(self, _evento):
        p = QPainter(self)
        p.drawPixmap(0, 0, self._vetro())
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.disegna(p, QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5))
        p.end()

    def disegna(self, p, rect):
        pass


# ------------------------------------------------------------------ orologio
class Orologio(Riquadro):
    CHIAVE = "orologio"
    TITOLO = ""
    TINTA = g.VIOLA
    ALTEZZA = 104

    def disegna(self, p, rect):
        adesso = time.localtime()
        centro = rect.center().x()
        ora = time.strftime("%H:%M", adesso)
        larga = g.scrivi(p, centro, 60, ora, 44, 300, g.TESTO, "centro", -1.0)
        g.scrivi(p, centro + larga / 2 + 7, 60, time.strftime("%S", adesso), 15, 600,
                 g.velato(g.VIOLA_C, 230), "sx")
        giorno = f"{GIORNI[adesso.tm_wday]} {adesso.tm_mday} {MESI[adesso.tm_mon - 1]}"
        g.scrivi(p, centro, 84, giorno, 12, 600, g.TESTO_2, "centro", 0.3)


# ------------------------------------------------------------------ processore
class Processore(Riquadro):
    CHIAVE = "cpu"
    TITOLO = "Processore"
    TINTA = g.BLU

    def leggi(self, stato):
        cpu = stato.get("cpu", {})
        self.punta("uso", cpu.get("uso", 0))
        for i, valore in enumerate(cpu.get("core", [])):
            self.punta(f"core{i}", valore)

    def altezza_voluta(self):
        quanti = len(self.stato.get("cpu", {}).get("core", []) or [1])
        return 196 + (22 if quanti <= 16 else 0)

    def disegna(self, p, rect):
        cpu = self.stato.get("cpu", {})
        storia = self.stato.get("storia", {}).get("cpu", [])
        uso = self.v("uso")
        tinta = g.colore_carico(uso, self.TINTA)

        centro = QPointF(rect.left() + 56, 92)
        g.anello(p, centro, 36, uso, tinta, 10)
        g.scrivi(p, centro.x(), centro.y() + 6, f"{uso:.0f}", 26, 300, g.TESTO, "centro", -0.5)
        g.scrivi(p, centro.x() + 21, centro.y() + 6, "%", 11, 600, g.TESTO_2, "sx")

        x = rect.left() + 108
        dx = rect.right() - IMBOTTITURA
        g.scrivi(p, x, 68, g.accorcia(p, cpu.get("nome", ""), 11, 600, dx - x), 11, 600, g.TESTO)
        mhz = cpu.get("mhz") or 0
        g.scrivi(p, x, 90, f"{mhz / 1000:.2f} GHz" if mhz else "—", 15, 600, g.velato(self.TINTA, 255))
        g.scrivi(p, x, 110, f"{cpu.get('fisici', 0)} nuclei · {cpu.get('logici', 0)} thread", 11, 500, g.TESTO_2)
        gradi = cpu.get("gradi")
        if gradi:
            g.scrivi(p, dx, 90, f"{gradi:.0f}°", 15, 600,
                     g.colore_carico(min(100, max(0, (gradi - 35) * 1.6)), g.AMBRA), "dx")

        quanti = len(cpu.get("core", []))
        y = 126
        if quanti and quanti <= 16:
            g.colonne(p, QRectF(rect.left() + IMBOTTITURA, y, rect.width() - IMBOTTITURA * 2, 20),
                      [self.v(f"core{i}") for i in range(quanti)], self.TINTA)
            y += 30
        g.grafico_in_cache(p, self, "cpu", self.stato.get("quando", 0),
                           QRectF(rect.left() + IMBOTTITURA, y, rect.width() - IMBOTTITURA * 2,
                                  rect.bottom() - y - 12), [(storia, tinta, 100, True)])


# ------------------------------------------------------------------ memoria
class Memoria(Riquadro):
    CHIAVE = "memoria"
    TITOLO = "Memoria"
    TINTA = g.VIOLA
    ALTEZZA = 150

    def leggi(self, stato):
        memoria = stato.get("memoria", {})
        self.punta("uso", memoria.get("percento", 0))
        self.punta("scambio", memoria.get("scambio_percento", 0))

    def disegna(self, p, rect):
        memoria = self.stato.get("memoria", {})
        uso = self.v("uso")
        tinta = g.colore_carico(uso, self.TINTA)
        sx = rect.left() + IMBOTTITURA
        dx = rect.right() - IMBOTTITURA

        larga = g.scrivi(p, sx, 60, f"{uso:.0f}", 30, 300, g.TESTO, "sx", -0.5)
        g.scrivi(p, sx + larga + 3, 60, "%", 12, 600, g.TESTO_2)
        g.scrivi(p, dx, 52, misura(memoria.get("usata", 0)), 13, 700, g.velato(tinta, 255), "dx")
        g.scrivi(p, dx, 68, "su " + misura(memoria.get("totale", 0)), 11, 500, g.TESTO_2, "dx")

        g.barra(p, QRectF(sx, 76, rect.width() - IMBOTTITURA * 2, 9), uso, tinta)
        g.scrivi(p, sx, 104, "Libera " + misura(memoria.get("disponibile", 0)), 11, 500, g.TESTO_2)

        totale_scambio = memoria.get("scambio_totale", 0)
        if totale_scambio:
            g.scrivi(p, sx, 126, "File di scambio", 11, 500, g.TESTO_3)
            g.scrivi(p, dx, 126, f"{misura(memoria.get('scambio_usato', 0))} / {misura(totale_scambio)}",
                     11, 600, g.TESTO_2, "dx")
            g.barra(p, QRectF(sx, 132, rect.width() - IMBOTTITURA * 2, 5),
                    self.v("scambio"), g.ROSA, fondo=22)


# ------------------------------------------------------------------ dischi
class Dischi(Riquadro):
    CHIAVE = "dischi"
    TITOLO = "Dischi"
    TINTA = g.CIANO

    def leggi(self, stato):
        for i, disco in enumerate(stato.get("dischi", [])):
            self.punta(f"d{i}", disco.get("percento", 0))

    def altezza_voluta(self):
        return 46 + max(1, len(self.stato.get("dischi", []))) * 40

    def disegna(self, p, rect):
        sx = rect.left() + IMBOTTITURA
        dx = rect.right() - IMBOTTITURA
        io = self.stato.get("disco_io", {})
        g.scrivi(p, dx, 24, f"↓ {velocita(io.get('lettura', 0))}   ↑ {velocita(io.get('scrittura', 0))}",
                 10, 600, g.TESTO_3, "dx")
        y = 48
        for i, disco in enumerate(self.stato.get("dischi", [])):
            percento = self.v(f"d{i}")
            tinta = g.colore_carico(percento, self.TINTA)
            g.scrivi(p, sx, y, disco.get("nome", "?"), 12, 700, g.TESTO)
            g.scrivi(p, dx, y, f"{misura(disco.get('totale', 0) - disco.get('usato', 0))} liberi",
                     11, 500, g.TESTO_2, "dx")
            g.barra(p, QRectF(sx, y + 8, rect.width() - IMBOTTITURA * 2, 7), percento, tinta)
            y += 40


# ------------------------------------------------------------------ rete
class Rete(Riquadro):
    CHIAVE = "rete"
    TITOLO = "Rete"
    TINTA = g.VERDE
    ALTEZZA = 148

    def leggi(self, stato):
        rete = stato.get("rete", {})
        self.punta("giu", rete.get("giu", 0))
        self.punta("su", rete.get("su", 0))

    def disegna(self, p, rect):
        rete = self.stato.get("rete", {})
        storia = self.stato.get("storia", {})
        sx = rect.left() + IMBOTTITURA
        meta = rect.center().x()

        g.scrivi(p, sx, 48, "↓", 13, 700, g.velato(g.VERDE, 255))
        g.scrivi(p, sx + 16, 50, velocita(self.v("giu")), 16, 600, g.TESTO)
        g.scrivi(p, sx, 68, "scaricati " + misura(rete.get("giu_totale", 0)), 10, 500, g.TESTO_3)

        g.scrivi(p, meta + 6, 48, "↑", 13, 700, g.velato(g.BLU, 255))
        g.scrivi(p, meta + 22, 50, velocita(self.v("su")), 16, 600, g.TESTO)
        g.scrivi(p, meta + 6, 68, "inviati " + misura(rete.get("su_totale", 0)), 10, 500, g.TESTO_3)

        tetto = max(max(storia.get("giu", [0]) or [0]), max(storia.get("su", [0]) or [0]), 65536) * 1.0
        larghezza = rect.width() - IMBOTTITURA * 2
        area = QRectF(sx, 82, larghezza, rect.bottom() - 82 - 12)
        g.grafico_in_cache(p, self, "rete", self.stato.get("quando", 0), area,
                           [(storia.get("giu", []), g.VERDE, tetto, True),
                            (storia.get("su", []), g.BLU, tetto, False)])


# ------------------------------------------------------------------ programmi
class Programmi(Riquadro):
    CHIAVE = "processi"
    TITOLO = "Programmi"
    TINTA = g.AMBRA
    ALTEZZA = 172

    def disegna(self, p, rect):
        processi = self.stato.get("processi", {})
        sx = rect.left() + IMBOTTITURA
        dx = rect.right() - IMBOTTITURA
        g.scrivi(p, dx, 24, f"{processi.get('quanti', 0)} attivi", 10, 600, g.TESTO_3, "dx")
        y = 48
        elenco = processi.get("cpu", [])
        if not elenco:
            g.scrivi(p, sx, y + 10, "Sto guardando…", 11, 500, g.TESTO_3)
            return
        for voce in elenco[:5]:
            quota = min(100.0, voce.get("cpu", 0))
            g.scrivi(p, sx, y, g.accorcia(p, voce.get("nome", "?"), 11, 600, rect.width() - 120),
                     11, 600, g.TESTO)
            g.scrivi(p, dx, y, f"{quota:.1f}%", 11, 700, g.velato(g.colore_carico(quota * 4, self.TINTA), 255), "dx")
            g.scrivi(p, dx - 46, y, misura(voce.get("memoria", 0)), 10, 500, g.TESTO_3, "dx")
            g.barra(p, QRectF(sx, y + 6, rect.width() - IMBOTTITURA * 2, 4),
                    min(100.0, quota * 4), self.TINTA, fondo=18)
            y += 24


# ------------------------------------------------------------------ scheda video
class SchedaVideo(Riquadro):
    CHIAVE = "gpu"
    TITOLO = "Scheda video"
    TINTA = g.ROSA
    ALTEZZA = 118

    def leggi(self, stato):
        gpu = stato.get("sistema", {}).get("gpu") or {}
        self.punta("uso", gpu.get("uso", 0))
        self.punta("memoria", 100 * gpu.get("usata_mb", 0) / max(1, gpu.get("totale_mb", 1)))

    def disegna(self, p, rect):
        gpu = self.stato.get("sistema", {}).get("gpu") or {}
        sx = rect.left() + IMBOTTITURA
        dx = rect.right() - IMBOTTITURA
        g.scrivi(p, sx, 48, g.accorcia(p, gpu.get("nome", "—"), 11, 600, rect.width() - 70), 11, 600, g.TESTO)
        gradi = gpu.get("gradi")
        if gradi:
            g.scrivi(p, dx, 48, f"{gradi:.0f}°", 12, 700, g.TESTO_2, "dx")
        uso = self.v("uso")
        g.scrivi(p, sx, 74, f"{uso:.0f}%", 16, 600, g.velato(g.colore_carico(uso, self.TINTA), 255))
        g.scrivi(p, dx, 74, f"{gpu.get('usata_mb', 0):.0f} / {gpu.get('totale_mb', 0):.0f} MB", 11, 500,
                 g.TESTO_2, "dx")
        g.barra(p, QRectF(sx, 84, rect.width() - IMBOTTITURA * 2, 7), uso, self.TINTA)
        g.barra(p, QRectF(sx, 98, rect.width() - IMBOTTITURA * 2, 5), self.v("memoria"), g.VIOLA, fondo=22)


# ------------------------------------------------------------------ sistema
class Sistema(Riquadro):
    CHIAVE = "sistema"
    TITOLO = "Sistema"
    TINTA = g.VIOLA_C

    def leggi(self, stato):
        batteria = stato.get("sistema", {}).get("batteria")
        if batteria:
            self.punta("batteria", batteria.get("percento", 0))

    def altezza_voluta(self):
        return 118 + (34 if (self.stato.get("sistema", {}).get("batteria")) else 0)

    def disegna(self, p, rect):
        sistema = self.stato.get("sistema", {})
        sx = rect.left() + IMBOTTITURA
        dx = rect.right() - IMBOTTITURA

        def riga(y, etichetta, valore, colore=g.TESTO):
            g.scrivi(p, sx, y, etichetta, 11, 500, g.TESTO_3)
            g.scrivi(p, dx, y, g.accorcia(p, valore, 11, 600, rect.width() - 110), 11, 600, colore, "dx")

        riga(48, "Computer", sistema.get("computer", "—"))
        riga(70, "Sistema", sistema.get("sistema", "—"))
        riga(92, "Acceso da", durata(sistema.get("acceso_da", 0)), g.velato(self.TINTA, 255))

        batteria = sistema.get("batteria")
        if batteria:
            carica = self.v("batteria")
            tinta = g.VERDE if batteria.get("collegata") or carica > 40 else (
                g.ROSSO if carica < 15 else g.AMBRA)
            g.scrivi(p, sx, 118, "Batteria", 11, 500, g.TESTO_3)
            testo = f"{carica:.0f}%" + (" · in carica" if batteria.get("collegata") else "")
            g.scrivi(p, dx, 118, testo, 11, 700, g.velato(tinta, 255), "dx")
            g.barra(p, QRectF(sx, 126, rect.width() - IMBOTTITURA * 2, 6), carica, tinta)


TIPI = {c.CHIAVE: c for c in (Orologio, Processore, Memoria, Dischi, Rete, Programmi, SchedaVideo, Sistema)}
NOMI = {"orologio": "Orologio", "cpu": "Processore", "memoria": "Memoria", "dischi": "Dischi",
        "rete": "Rete", "processi": "Programmi", "gpu": "Scheda video", "sistema": "Sistema"}
