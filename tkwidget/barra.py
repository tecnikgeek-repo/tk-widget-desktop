"""La barra: una lastra di vetro agganciata al bordo dello schermo con i riquadri uno sotto l'altro.

Su Windows può anche riservarsi il suo spazio sul desktop (come la barra di Windows Vista): le finestre
ingrandite si fermano prima e non le finiscono sotto.
"""
import time

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import QApplication, QMenu, QScrollArea, QVBoxLayout, QWidget

from tkwidget import grafica as g
from tkwidget import riquadri as R
from tkwidget.util import IS_WIN

LINGUETTA = 6         # quanto resta visibile quando la barra si ritira


# ------------------------------------------------------------------ spazio riservato (Windows)
class SpazioRiservato:
    """SHAppBarMessage: chiede a Windows di tenere libero il bordo dello schermo."""

    def __init__(self):
        self.attiva = False
        self.hwnd = None
        self._shell = None
        self._dati = None
        if IS_WIN:
            import ctypes
            from ctypes import wintypes

            class APPBARDATA(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND),
                            ("uCallbackMessage", wintypes.UINT), ("uEdge", wintypes.UINT),
                            ("rc", wintypes.RECT), ("lParam", wintypes.LPARAM)]

            self._struttura = APPBARDATA
            self._shell = ctypes.windll.shell32

    def _messaggio(self, codice, hwnd, lato=None, rect=None):
        import ctypes
        dati = self._struttura()
        dati.cbSize = ctypes.sizeof(self._struttura)
        dati.hWnd = hwnd
        dati.uCallbackMessage = 0
        if lato is not None:
            dati.uEdge = lato
        if rect is not None:
            dati.rc.left, dati.rc.top, dati.rc.right, dati.rc.bottom = rect
        self._shell.SHAppBarMessage(codice, ctypes.byref(dati))
        return dati

    def prendi(self, hwnd, a_destra, rect_fisico):
        """Chiede a Windows lo spazio sul bordo e restituisce il rettangolo CONCESSO (pixel veri).

        Il posto va chiesto con ABM_QUERYPOS: è Windows a tenere conto della barra delle applicazioni
        e delle altre barre laterali. Guardare invece «l'area di lavoro» sarebbe un cane che si morde
        la coda, perché quell'area la restringiamo noi stessi a ogni giro.
        """
        if not self._shell:
            return None
        try:
            if not self.attiva:
                self._messaggio(0, hwnd)          # ABM_NEW
                self.attiva = True
                self.hwnd = hwnd
            lato = 2 if a_destra else 0           # ABE_RIGHT / ABE_LEFT
            risposta = self._messaggio(2, hwnd, lato, rect_fisico)        # ABM_QUERYPOS
            rc = risposta.rc
            larghezza = rect_fisico[2] - rect_fisico[0]
            if a_destra:
                concesso = (rc.right - larghezza, rc.top, rc.right, rc.bottom)
            else:
                concesso = (rc.left, rc.top, rc.left + larghezza, rc.bottom)
            self._messaggio(3, hwnd, lato, concesso)                      # ABM_SETPOS
            return concesso
        except Exception:
            return None

    def lascia(self):
        if self.attiva and self._shell and self.hwnd:
            try:
                self._messaggio(1, self.hwnd)     # ABM_REMOVE
            except Exception:
                pass
        self.attiva = False


# ------------------------------------------------------------------ pulsantini della testata
class Pulsante(QWidget):
    premuto = Signal()

    def __init__(self, segno, suggerimento, parent=None):
        super().__init__(parent)
        self.segno = segno
        self.sopra = False
        self.setFixedSize(26, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(suggerimento)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def enterEvent(self, _e):
        self.sopra = True
        self.update()

    def leaveEvent(self, _e):
        self.sopra = False
        self.update()

    def mouseReleaseEvent(self, e):
        if self.rect().contains(e.position().toPoint()):
            self.premuto.emit()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g.velato(QColor(255, 255, 255), 38 if self.sopra else 16))
        p.drawEllipse(rect)
        penna = QPen(g.TESTO if self.sopra else g.velato(g.TESTO_2, 230), 1.6)
        penna.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(penna)
        p.setBrush(Qt.BrushStyle.NoBrush)
        c = rect.center()
        if self.segno == "ingranaggio":
            p.drawEllipse(c, 3.1, 3.1)
            import math
            for i in range(6):
                angolo = math.radians(i * 60)
                dx, dy = math.cos(angolo), math.sin(angolo)
                p.drawLine(c.x() + dx * 5.4, c.y() + dy * 5.4, c.x() + dx * 7.6, c.y() + dy * 7.6)
        elif self.segno in ("chevron", "chevron_sx"):
            verso = 1 if self.segno == "chevron" else -1
            p.drawLine(c.x() - 2 * verso, c.y() - 4, c.x() + 2.4 * verso, c.y())
            p.drawLine(c.x() + 2.4 * verso, c.y(), c.x() - 2 * verso, c.y() + 4)
        elif self.segno == "chiudi":
            p.drawLine(c.x() - 4, c.y() - 4, c.x() + 4, c.y() + 4)
            p.drawLine(c.x() + 4, c.y() - 4, c.x() - 4, c.y() + 4)
        p.end()


class Testata(QWidget):
    """Nome del programma e i tre pulsantini."""
    impostazioni = Signal()
    ritira = Signal()
    chiudi = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(38)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.b_imp = Pulsante("ingranaggio", "Impostazioni", self)
        self.b_rit = Pulsante("chevron", "Ritira la barra", self)
        self.b_chi = Pulsante("chiudi", "Chiudi tk-widget", self)
        self.b_imp.premuto.connect(self.impostazioni.emit)
        self.b_rit.premuto.connect(self.ritira.emit)
        self.b_chi.premuto.connect(self.chiudi.emit)

    def resizeEvent(self, _e):
        y = (self.height() - 26) // 2
        x = self.width() - 12 - 26
        for pulsante in (self.b_chi, self.b_rit, self.b_imp):
            pulsante.move(x, y)
            x -= 30

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g.scrivi(p, 14, 25, "tk", 15, 800, g.TESTO, "sx", -0.2)
        g.scrivi(p, 14 + 19, 25, "-widget", 15, 300, g.velato(g.VIOLA_C, 245), "sx", -0.2)
        p.end()


# ------------------------------------------------------------------ la barra
class Barra(QWidget):
    """Finestra senza bordi agganciata al lato dello schermo."""
    chiesto_impostazioni = Signal()
    chiesta_chiusura = Signal()
    stacca_richiesto = Signal(str, object)       # un riquadro è stato trascinato fuori
    riquadro_toccato = Signal(str, object)       # clic secco su un riquadro

    def __init__(self, impostazioni, parent=None):
        super().__init__(parent)
        self.imp = impostazioni
        self.riquadri = []
        self.ritirata = False
        self._stato = {}
        self.spazio = SpazioRiservato()
        self._animazione = None
        self._fondo = None
        self._secondo = -1
        self.senza_fondo = False      # per le fotografie dei riquadri staccati
        self._sta_sistemando = False

        self.setWindowTitle("tk-widget")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self.testata = Testata(self)
        self.testata.impostazioni.connect(self.chiesto_impostazioni.emit)
        self.testata.ritira.connect(lambda: self.ritira(True))
        self.testata.chiudi.connect(self.chiesta_chiusura.emit)

        self.pagina = QWidget()
        self.pagina.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.colonna = QVBoxLayout(self.pagina)
        self.colonna.setContentsMargins(R.MARGINE, 0, R.MARGINE, R.MARGINE)
        self.colonna.setSpacing(10)
        self.colonna.addStretch(1)

        self.scorri = QScrollArea(self)
        self.scorri.setWidget(self.pagina)
        self.scorri.setWidgetResizable(True)
        self.scorri.setFrameShape(QScrollArea.Shape.NoFrame)
        self.scorri.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scorri.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scorri.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.scorri.viewport().setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.scorri.setStyleSheet("""
            QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }
            QScrollBar:vertical { background: transparent; width: 7px; margin: 2px 1px; }
            QScrollBar::handle:vertical { background: rgba(255,255,255,45); border-radius: 3px; min-height: 40px; }
            QScrollBar::handle:vertical:hover { background: rgba(255,255,255,80); }
            QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { height:0; background:transparent; }
        """)

        self.setMouseTracking(True)
        self._timer_ritiro = QTimer(self)
        self._timer_ritiro.setSingleShot(True)
        self._timer_ritiro.setInterval(900)
        self._timer_ritiro.timeout.connect(lambda: self.ritira(True))

        self.applica_impostazioni()

    # ------------------------------------------------------------ riquadri
    def costruisci_riquadri(self):
        """Rifà la colonna: i riquadri staccati sul desktop qui non ci sono."""
        for riquadro in self.riquadri:
            riquadro.setParent(None)
            riquadro.deleteLater()
        self.riquadri = []
        liberi = dict(self.imp["liberi"] or {})
        for chiave in self.imp["riquadri"]:
            tipo = R.TIPI.get(chiave)
            if not tipo or chiave in liberi:
                continue
            riquadro = tipo(self.pagina)
            riquadro.setFixedHeight(riquadro.altezza_voluta())
            riquadro.stacca_richiesto.connect(self.stacca_richiesto.emit)
            riquadro.attivato.connect(lambda c, r=riquadro: self.riquadro_toccato.emit(c, r))
            self.colonna.insertWidget(self.colonna.count() - 1, riquadro)
            self.riquadri.append(riquadro)
            if self._stato:
                riquadro.aggiorna(self._stato)
                riquadro.setFixedHeight(riquadro.altezza_voluta())

    def ha_riquadri(self):
        return bool(self.riquadri)

    def nuovi_dati(self, stato):
        self._stato = stato
        for riquadro in self.riquadri:
            riquadro.aggiorna(stato)
            voluta = riquadro.altezza_voluta()
            if riquadro.height() != voluta:
                riquadro.setFixedHeight(voluta)

    def anima(self, dt):
        acceso = bool(self.imp["animazioni"])
        secondo = int(time.time())
        cambiato_secondo = secondo != self._secondo
        self._secondo = secondo
        for riquadro in self.riquadri:
            muove = riquadro.anima(dt, acceso)
            if muove or (cambiato_secondo and riquadro.CHIAVE == "orologio"):
                riquadro.update()

    # ------------------------------------------------------------ posizione e aspetto
    def schermo_scelto(self):
        schermi = QApplication.screens()
        indice = int(self.imp["schermo"] or 0)
        return schermi[indice] if 0 <= indice < len(schermi) else QApplication.primaryScreen()

    def applica_impostazioni(self):
        bandiere = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                    Qt.WindowType.WindowDoesNotAcceptFocus)
        if self.imp["sopra_le_finestre"]:
            bandiere |= Qt.WindowType.WindowStaysOnTopHint
        if self.windowFlags() != bandiere:
            visibile = self.isVisible()
            self.setWindowFlags(bandiere)
            if visibile:
                self.show()
        self.setWindowOpacity(max(40, min(100, int(self.imp["opacita"]))) / 100.0)
        self.costruisci_riquadri()
        self.sistemati()

    def sistemati(self):
        """Mette la barra sul bordo giusto, alta quanto lo spazio che le spetta."""
        self._fondo = None
        self._sta_sistemando = True
        schermo = self.schermo_scelto()
        larghezza = max(220, min(600, int(self.imp["larghezza"])))
        margine_alto = max(0, int(self.imp["margine_alto"] or 0))
        destra = self.imp["lato"] != "sinistra"
        riserva = bool(IS_WIN and self.imp["riserva_spazio"] and not self.imp["nascondi_da_sola"])

        posto = None
        if riserva:
            tutto = schermo.geometry()
            rapporto = schermo.devicePixelRatio()
            x_voluta = (tutto.right() - larghezza + 1) if destra else tutto.left()
            voluto = (round(x_voluta * rapporto), round((tutto.top() + margine_alto) * rapporto),
                      round((x_voluta + larghezza) * rapporto), round((tutto.bottom() + 1) * rapporto))
            concesso = self.spazio.prendi(int(self.winId()), destra, voluto)
            if concesso:
                posto = QRect(round(concesso[0] / rapporto), round(concesso[1] / rapporto),
                              round((concesso[2] - concesso[0]) / rapporto),
                              round((concesso[3] - concesso[1]) / rapporto))
        if posto is None:
            self.spazio.lascia()
            lavoro = schermo.availableGeometry()
            posto = QRect((lavoro.right() - larghezza + 1) if destra else lavoro.left(),
                          lavoro.top() + margine_alto, larghezza, lavoro.height() - margine_alto)

        self.setGeometry(posto)
        self.testata.setGeometry(0, 0, posto.width(), 38)
        self.scorri.setGeometry(0, 38, posto.width(), posto.height() - 38)
        self._x_aperta = posto.x()
        bordo = schermo.geometry()
        self._x_chiusa = (bordo.right() - LINGUETTA + 1) if destra else (bordo.left() - posto.width() + LINGUETTA)
        self.testata.b_rit.segno = "chevron" if destra else "chevron_sx"
        self.testata.b_rit.update()
        if self.ritirata:
            self.move(self._x_chiusa, posto.y())
        QTimer.singleShot(1500, self._fine_sistemazione)

    def _fine_sistemazione(self):
        self._sta_sistemando = False

    # ------------------------------------------------------------ ritiro
    def ritira(self, si):
        if not self.imp["nascondi_da_sola"] and si:
            return
        if si == self.ritirata:
            return
        self.ritirata = si
        meta = self._x_chiusa if si else self._x_aperta
        self._animazione = QPropertyAnimation(self, b"pos", self)
        self._animazione.setDuration(220)
        self._animazione.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animazione.setStartValue(self.pos())
        self._animazione.setEndValue(QPoint(meta, self.y()))
        self._animazione.start()

    def enterEvent(self, _e):
        self._timer_ritiro.stop()
        if self.ritirata:
            self.ritira(False)

    def leaveEvent(self, _e):
        if self.imp["nascondi_da_sola"] and not self.ritirata:
            self._timer_ritiro.start()

    # ------------------------------------------------------------ finestra
    def contextMenuEvent(self, evento):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background:#0f172a; color:#e2e8f0; border:1px solid rgba(255,255,255,30);
                    border-radius:10px; padding:6px; }
            QMenu::item { padding:7px 16px; border-radius:7px; }
            QMenu::item:selected { background:#8b5cf6; color:#fff; }
            QMenu::separator { height:1px; background:rgba(255,255,255,24); margin:5px 8px; }
        """)
        menu.addAction("Impostazioni…", self.chiesto_impostazioni.emit)
        menu.addAction("Dall'altro lato", self._cambia_lato)
        menu.addSeparator()
        menu.addAction("Chiudi tk-widget", self.chiesta_chiusura.emit)
        menu.exec(evento.globalPos())

    def _cambia_lato(self):
        self.imp["lato"] = "sinistra" if self.imp["lato"] != "sinistra" else "destra"
        self.spazio.lascia()
        self.sistemati()

    def paintEvent(self, _e):
        """Il fondo (notte con aurora) non cambia mai: si disegna una volta e si riusa."""
        if self.senza_fondo:
            return
        if self._fondo is None or self._fondo.size() != self.size() * self.devicePixelRatio():
            lastra = QPixmap(self.size() * self.devicePixelRatio())
            lastra.setDevicePixelRatio(self.devicePixelRatio())
            lastra.fill(Qt.GlobalColor.transparent)
            disegno = QPainter(lastra)
            disegno.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._disegna_fondo(disegno)
            disegno.end()
            self._fondo = lastra
        p = QPainter(self)
        p.drawPixmap(0, 0, self._fondo)
        p.end()

    def _disegna_fondo(self, p):
        rect = QRectF(self.rect())
        destra = self.imp["lato"] != "sinistra"
        raggio = 20
        percorso = QPainterPath()
        if destra:
            percorso.addRoundedRect(QRectF(rect.left(), rect.top(), rect.width() + raggio, rect.height()),
                                    raggio, raggio)
        else:
            percorso.addRoundedRect(QRectF(rect.left() - raggio, rect.top(), rect.width() + raggio, rect.height()),
                                    raggio, raggio)
        percorso = percorso.intersected(_rettangolo(rect))

        fondo = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        fondo.setColorAt(0.0, QColor(13, 18, 38, 232))
        fondo.setColorAt(0.5, QColor(9, 13, 26, 238))
        fondo.setColorAt(1.0, QColor(12, 15, 32, 232))
        p.fillPath(percorso, fondo)

        for centro, colore, forza in ((0.06, g.VIOLA, 70), (0.42, g.CIANO, 42), (0.86, g.ROSA, 40)):
            alone = QRadialGradient(rect.center().x(), rect.top() + rect.height() * centro, rect.width() * 1.5)
            alone.setColorAt(0.0, g.velato(colore, forza))
            alone.setColorAt(1.0, g.velato(colore, 0))
            p.fillPath(percorso, alone)

        p.setPen(QPen(g.velato(QColor(255, 255, 255), 30), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        bordo = rect.left() + 0.5 if destra else rect.right() - 0.5
        p.drawLine(bordo, rect.top() + raggio, bordo, rect.bottom() - raggio)

    def closeEvent(self, evento):
        self.spazio.lascia()
        super().closeEvent(evento)


def _rettangolo(rect):
    percorso = QPainterPath()
    percorso.addRect(rect)
    return percorso
