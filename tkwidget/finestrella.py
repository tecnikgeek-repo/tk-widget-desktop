"""Riquadri staccati dalla barra: ogni riquadro diventa una finestrella libera sul desktop.

Come i gadget di Windows Vista, che si potevano trascinare fuori dalla barra laterale: si prende un
riquadro, lo si porta dove si vuole e resta lì. Riportandolo sul bordo dello schermo torna in barra.
"""
from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from tkwidget import riquadri as R
from tkwidget.lingua import T

LARGHEZZA_MINIMA = 200
LARGHEZZA_MASSIMA = 560
VICINO_AL_BORDO = 90        # entro quanti pixel dal bordo dello schermo il riquadro rientra in barra

STILE_MENU = """
QMenu { background:#0f172a; color:#e2e8f0; border:1px solid rgba(255,255,255,30);
        border-radius:10px; padding:6px; }
QMenu::item { padding:7px 16px; border-radius:7px; }
QMenu::item:selected { background:#8b5cf6; color:#fff; }
QMenu::separator { height:1px; background:rgba(255,255,255,24); margin:5px 8px; }
"""


class Finestrella(QWidget):
    """Una finestra senza bordi che contiene un solo riquadro."""
    spostata = Signal(str)
    rientrata = Signal(str)
    chiesto_impostazioni = Signal()
    chiesta_chiusura = Signal(str)

    def __init__(self, chiave, impostazioni, barra=None, parent=None):
        super().__init__(parent)
        self.chiave = chiave
        self.imp = impostazioni
        self.barra = barra          # serve per capire se il riquadro è stato rimesso nella barra
        self._trascino = False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowTitle("tk-widget — " + R.NOMI.get(chiave, chiave))
        self.aggiorna_bandiere()

        self.riquadro = R.TIPI[chiave](self)
        self.riquadro.libero = True
        self.riquadro.move(0, 0)

        self._offset = QPoint(0, 0)
        self._insegue = QTimer(self)
        self._insegue.setInterval(16)
        self._insegue.timeout.connect(self._segui_il_mouse)

    # ------------------------------------------------------------ aspetto
    def aggiorna_bandiere(self):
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

    def misure(self):
        """Posizione e larghezza salvate per questo riquadro."""
        valori = dict(self.imp["liberi"]).get(self.chiave) or {}
        return (int(valori.get("x", 200)), int(valori.get("y", 200)),
                int(valori.get("larghezza", max(LARGHEZZA_MINIMA, int(self.imp["larghezza"]) - 24))))

    def salva_misure(self, x=None, y=None, larghezza=None):
        liberi = dict(self.imp["liberi"])
        vecchie = self.misure()
        liberi[self.chiave] = {"x": int(vecchie[0] if x is None else x),
                               "y": int(vecchie[1] if y is None else y),
                               "larghezza": int(vecchie[2] if larghezza is None else larghezza)}
        self.imp["liberi"] = liberi

    def sistemati(self):
        x, y, larghezza = self.misure()
        altezza = self.riquadro.altezza_voluta()
        self.setGeometry(QRect(x, y, larghezza, altezza))
        self.riquadro.setGeometry(0, 0, larghezza, altezza)
        self.dentro_lo_schermo()

    def dentro_lo_schermo(self):
        """Se un monitor viene staccato, il riquadro non deve restare fuori dal mondo."""
        schermo = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
        bordi = schermo.availableGeometry()
        x = min(max(self.x(), bordi.left() - self.width() + 60), bordi.right() - 60)
        y = min(max(self.y(), bordi.top()), bordi.bottom() - 40)
        if (x, y) != (self.x(), self.y()):
            self.move(x, y)
            self.salva_misure(x, y)

    # ------------------------------------------------------------ dati
    def nuovi_dati(self, stato):
        self.riquadro.aggiorna(stato)
        voluta = self.riquadro.altezza_voluta()
        if self.height() != voluta:
            self.resize(self.width(), voluta)
        self.riquadro.setGeometry(0, 0, self.width(), self.height())

    def anima(self, dt, acceso, cambiato_secondo):
        if self.riquadro.anima(dt, acceso) or (cambiato_secondo and self.riquadro.CHIAVE == "orologio"):
            self.riquadro.update()

    # ------------------------------------------------------------ trascinamento
    def prendi_al_volo(self, offset):
        """Appena staccata dalla barra: insegue il mouse finché il tasto resta premuto."""
        self._offset = offset
        self._insegue.start()

    def _segui_il_mouse(self):
        if not (QApplication.mouseButtons() & Qt.MouseButton.LeftButton):
            self._insegue.stop()
            self._posa()
            return
        self.move(QCursor.pos() - self._offset)

    def trascina_da(self, offset):
        self._offset = offset
        self._trascino = True

    def muovi_a(self, posizione_globale):
        if self._trascino:
            self.move(posizione_globale - self._offset)

    def lascia(self):
        if self._trascino:
            self._trascino = False
            self._posa()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.trascina_da(e.position().toPoint())

    def mouseMoveEvent(self, e):
        self.muovi_a(e.globalPosition().toPoint())

    def mouseReleaseEvent(self, _e):
        self.lascia()

    def _posa(self):
        """Fine del trascinamento: o torna in barra, o si ferma dov'è."""
        self.dentro_lo_schermo()
        if self._lasciato_dentro_la_barra():
            self.rientrata.emit(self.chiave)
            return
        self.salva_misure(self.x(), self.y())
        self.spostata.emit(self.chiave)

    def _lasciato_dentro_la_barra(self):
        """Rientra solo se il riquadro viene mollato con il mouse DENTRO la barra, e solo se la barra
        è lì da vedere. Il bordo dello schermo non basta: si deve poter appoggiare un riquadro in
        basso a destra senza che venga risucchiato."""
        barra = self.barra() if callable(self.barra) else self.barra
        if barra is None or not barra.isVisible():
            return False
        return barra.geometry().contains(QCursor.pos())

    # ------------------------------------------------------------ menu
    def contextMenuEvent(self, evento):
        menu = QMenu(self)
        menu.setStyleSheet(STILE_MENU)
        menu.addAction(T("Rimetti nella barra"), lambda: self.rientrata.emit(self.chiave))
        menu.addAction(T("Più largo"), lambda: self.cambia_larghezza(40))
        menu.addAction(T("Più stretto"), lambda: self.cambia_larghezza(-40))
        menu.addSeparator()
        menu.addAction(T("Impostazioni…"), self.chiesto_impostazioni.emit)
        menu.addAction(T("Nascondi questo riquadro"), lambda: self.chiesta_chiusura.emit(self.chiave))
        menu.exec(evento.globalPos())

    def cambia_larghezza(self, quanto):
        larghezza = max(LARGHEZZA_MINIMA, min(LARGHEZZA_MASSIMA, self.width() + quanto))
        self.salva_misure(larghezza=larghezza)
        self.resize(larghezza, self.riquadro.altezza_voluta())
        self.riquadro.setGeometry(0, 0, larghezza, self.height())

    def wheelEvent(self, evento):
        """Rotella con Ctrl premuto: allarga e stringe il riquadro."""
        if evento.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.cambia_larghezza(20 if evento.angleDelta().y() > 0 else -20)
            evento.accept()
