"""Finestra delle impostazioni, nello stile dei software TecnikGeek: testata navy e schede bianche.

Ogni cambio si vede subito sulla barra: non ci sono «OK» e «Annulla» da ricordare.
"""
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QProgressBar,
                               QMessageBox, QPushButton, QScrollArea, QSlider, QSpinBox, QVBoxLayout, QWidget)

from tkwidget import APP_TITLE, AUTHOR_URL, DONATION_URL, URL_SORGENTE, VERSION
from tkwidget import riquadri as R
from tkwidget import updater
from tkwidget.lingua import CINESE_CSS, LINGUA, LINGUE, T, in_lingua
from tkwidget.store import da_store
from tkwidget.util import IS_WIN, avvio_automatico, data_dir, is_installed

NAVY = "#0f172a"
NAVY_2 = "#1e293b"
ACCENT = "#8b5cf6"
ACCENT_D = "#7c3aed"
ACCENT_L = "#ede9fe"
GRAY_100 = "#f1f5f9"
GRAY_200 = "#e2e8f0"
GRAY_300 = "#cbd5e1"
GRAY_500 = "#64748b"

STILE = f"""
QWidget#radice {{ background:#eef1f7; }}
QWidget {{ font-size:13px; color:{NAVY}; font-family:"Segoe UI",{CINESE_CSS}"Inter","Helvetica Neue",sans-serif; }}
QFrame#testata {{ background:{NAVY};
                  border-radius:0px; }}
QLabel#marchio {{ color:#fff; font-size:19px; font-weight:800; }}
QLabel#versione {{ color:{GRAY_300}; font-size:11px; }}
QLabel#pill {{ background:#16a34a; color:#fff; font-size:10px; font-weight:800; letter-spacing:1px;
               border-radius:9px; padding:3px 10px; }}
QFrame#card {{ background:#fff; border-radius:14px; }}
QLabel#titolo {{ color:{NAVY}; font-size:12px; font-weight:800; letter-spacing:1.4px; }}
QLabel#campo {{ color:{NAVY}; font-size:13px; font-weight:600; }}
QLabel#nota {{ color:{GRAY_500}; font-size:11px; }}
QSpinBox {{ background:{GRAY_100}; border:1px solid {GRAY_200}; border-radius:9px; min-height:34px;
            padding:0 4px; font-weight:700; color:{NAVY}; }}
QSpinBox:focus {{ border-color:{ACCENT}; background:#fff; }}
QSpinBox::up-button, QSpinBox::down-button {{ width:0; border:0; }}
QComboBox {{ background:{GRAY_100}; border:1px solid {GRAY_200}; border-radius:9px; padding:0 12px;
             min-height:36px; min-width:120px; }}
QComboBox:focus {{ border-color:{ACCENT}; background:#fff; }}
QComboBox::drop-down {{ border:0; width:26px; }}
QComboBox QAbstractItemView {{ background:#fff; border:1px solid {GRAY_200}; selection-background-color:{ACCENT_L};
                               selection-color:{NAVY}; outline:0; }}
QSlider {{ min-height:28px; background:transparent; }}
QPushButton {{ background:#fff; border:1px solid {GRAY_300}; border-radius:9px; padding:0 16px;
               min-height:34px; font-weight:600; }}
QPushButton:hover {{ background:{GRAY_100}; }}
QPushButton#accento {{ background:{ACCENT_D};
                       border:0; color:#fff; font-weight:800; }}
QPushButton#mini {{ min-width:28px; max-width:28px; min-height:28px; max-height:28px; padding:0;
                    border-radius:8px; font-weight:800; color:{GRAY_500}; }}
QPushButton#dove {{ min-height:26px; padding:0 10px; border-radius:13px; font-size:11px;
                    font-weight:700; color:{ACCENT_D}; background:{ACCENT_L}; border:0; }}
QPushButton#dove:hover {{ background:#ddd6fe; }}
QPushButton#mini:hover {{ background:{ACCENT_L}; border-color:{ACCENT}; color:{ACCENT_D}; }}
QFrame#caffe {{ background:#fef3c7; border:1px solid #fde68a; border-radius:12px; }}
QPushButton#caffebtn {{ background:#f59e0b; border:0; color:#fff; font-weight:800; }}
QPushButton#caffebtn:hover {{ background:#d97706; }}
QProgressBar {{ background:{GRAY_200}; border:0; border-radius:4px; }}
QProgressBar::chunk {{ background:{ACCENT};
                       border-radius:4px; }}
QScrollArea {{ background:transparent; border:0; }}
QScrollBar:vertical {{ background:transparent; width:10px; margin:2px; }}
QScrollBar::handle:vertical {{ background:{GRAY_300}; border-radius:5px; min-height:40px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height:0; }}
"""


def _in_parole(errore, quando_manca=None):
    """Niente errori tecnici a schermo: il dettaglio finisce nel registro, all'utente una frase chiara."""
    testo = str(errore or "")
    try:
        import os
        with open(os.path.join(data_dir(), "aggiornamenti.log"), "a", encoding="utf-8") as registro:
            registro.write(time.strftime("%d/%m/%Y %H:%M") + "  " + testo + "\n")
    except OSError:
        pass
    quando_manca = quando_manca or T("Per ora non c'è nessun aggiornamento pubblicato.")
    basso = testo.lower()
    if "404" in basso or "not found" in basso or "non valida" in basso:
        return quando_manca
    if any(parola in basso for parola in ("getaddrinfo", "name or service", "temporary failure",
                                          "nodename", "unreachable", "urlopen", "timed out",
                                          "timeout", "connection")):
        return T("Non sono riuscito a collegarmi: controlla la connessione a internet.")
    if "ssl" in basso or "certificate" in basso:
        return T("Il collegamento sicuro al sito non è riuscito. Riprova più tardi.")
    if "integro" in basso:
        return T("Il file scaricato non era integro: non ho installato niente. Riprova.")
    return T("Non sono riuscito a controllare adesso. Riprova più tardi.")


class _Filo(QThread):
    """Fa una cosa lenta (una richiesta al sito) senza inchiodare la finestra."""
    fatto = Signal(object, str)

    def __init__(self, cosa, parent=None):
        super().__init__(parent)
        self.cosa = cosa

    def run(self):
        try:
            self.fatto.emit(self.cosa(), "")
        except Exception as errore:
            self.fatto.emit(None, str(errore))


class Interruttore(QWidget):
    """Interruttore acceso/spento disegnato a mano (niente caselle di sistema)."""
    cambiato = Signal(bool)

    def __init__(self, acceso=False, parent=None):
        super().__init__(parent)
        self.acceso = bool(acceso)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, _e):
        self.acceso = not self.acceso
        self.update()
        self.cambiato.emit(self.acceso)

    def imposta(self, acceso):
        self.acceso = bool(acceso)
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(1, 3, 44, 20)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(ACCENT) if self.acceso else QColor(GRAY_300))
        p.drawRoundedRect(rect, 10, 10)
        x = rect.right() - 11 if self.acceso else rect.left() + 11
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QPointF(x, rect.center().y()), 8.5, 8.5)
        p.end()


class Cursore(QSlider):
    """Cursore disegnato a mano: il manico resta tondo e non si taglia mai ai due estremi."""
    RAGGIO = 9

    def __init__(self, parent=None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setFixedHeight(28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _x_del_manico(self):
        passo = self.maximum() - self.minimum()
        quota = 0.0 if passo <= 0 else (self.value() - self.minimum()) / passo
        corsa = self.width() - self.RAGGIO * 2
        return self.RAGGIO + corsa * quota

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        meta = self.height() / 2
        binario = QRectF(self.RAGGIO - 3, meta - 3, self.width() - (self.RAGGIO - 3) * 2, 6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(GRAY_200))
        p.drawRoundedRect(binario, 3, 3)

        x = self._x_del_manico()
        if x > binario.left():
            pieno = QRectF(binario.left(), binario.top(), x - binario.left(), binario.height())
            p.setBrush(QColor(ACCENT))
            p.drawRoundedRect(pieno, 3, 3)

        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(QColor(ACCENT_D if self.isSliderDown() else ACCENT), 2))
        p.drawEllipse(QPointF(x, meta), self.RAGGIO - 1, self.RAGGIO - 1)
        p.end()

    def mousePressEvent(self, e):
        self._porta_qui(e)
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.MouseButton.LeftButton:
            self._porta_qui(e)
        super().mouseMoveEvent(e)

    def _porta_qui(self, e):
        """Clic sul binario: il manico arriva dove si è cliccato, senza saltelli di pagina."""
        corsa = max(1, self.width() - self.RAGGIO * 2)
        quota = min(1.0, max(0.0, (e.position().x() - self.RAGGIO) / corsa))
        self.setValue(round(self.minimum() + quota * (self.maximum() - self.minimum())))


class Card(QFrame):
    def __init__(self, titolo, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.colonna = QVBoxLayout(self)
        self.colonna.setContentsMargins(18, 16, 18, 16)
        self.colonna.setSpacing(12)
        etichetta = QLabel(titolo.upper())
        self.etichetta = etichetta
        etichetta.setObjectName("titolo")
        self.colonna.addWidget(etichetta)

    def riga(self, testo, comando, nota="", nota_oggetto=None):
        riga = QHBoxLayout()
        riga.setSpacing(12)
        sinistra = QVBoxLayout()
        sinistra.setSpacing(2)
        nome = QLabel(testo)
        nome.setObjectName("campo")
        sinistra.addWidget(nome)
        if nota or nota_oggetto is not None:
            spiega = nota_oggetto if nota_oggetto is not None else QLabel(nota)
            spiega.setObjectName("nota")
            spiega.setWordWrap(True)
            sinistra.addWidget(spiega)
        riga.addLayout(sinistra, 1)
        riga.addWidget(comando, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.colonna.addLayout(riga)
        return comando


class FinestraImpostazioni(QWidget):
    """Impostazioni della barra. Quello che si cambia qui si vede subito."""
    cambiato = Signal()
    riquadri_cambiati = Signal()
    stacco_cambiato = Signal(str, bool)      # riquadro, True = sul desktop / False = in barra
    chiesta_chiusura = Signal()

    def __init__(self, impostazioni, parent=None):
        super().__init__(parent)
        self.imp = impostazioni
        self.setObjectName("radice")
        self.setWindowTitle(T("tk-widget — Impostazioni"))
        self.setStyleSheet(STILE)
        self.setMinimumWidth(520)

        fuori = QVBoxLayout(self)
        fuori.setContentsMargins(0, 0, 0, 0)
        fuori.setSpacing(0)
        fuori.addWidget(self._testata())

        corpo = QWidget()
        self.colonna = QVBoxLayout(corpo)
        self.colonna.setContentsMargins(20, 18, 20, 18)
        self.colonna.setSpacing(16)
        self._card_posizione()
        self._card_riquadri()
        self._card_letture()
        self._card_lingua()
        self._card_avvio()
        self._card_aggiornamenti()
        self._card_informazioni()
        self.colonna.addStretch(1)

        scorri = QScrollArea()
        scorri.setWidget(corpo)
        scorri.setWidgetResizable(True)
        scorri.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        fuori.addWidget(scorri, 1)

        piede = QHBoxLayout()
        piede.setContentsMargins(22, 14, 22, 20)   # i pulsanti non vanno mai a filo del bordo
        piede.setSpacing(10)
        firma = QLabel(f"{APP_TITLE} {VERSION} · TecnikGeek")
        firma.setObjectName("nota")
        piede.addWidget(firma, 1)
        # niente «Assistenza» qui: faceva la stessa cosa di «Scrivimi» nella card Informazioni
        chiudi = QPushButton(T("Chiudi"))
        chiudi.setObjectName("accento")
        chiudi.clicked.connect(self.hide)
        piede.addWidget(chiudi)
        fuori.addLayout(piede)

        self.dentro_lo_schermo()

    # ------------------------------------------------------------ testata
    def _testata(self):
        testata = QFrame()
        testata.setObjectName("testata")
        testata.setFixedHeight(74)
        riga = QHBoxLayout(testata)
        riga.setContentsMargins(22, 0, 22, 0)
        riga.setSpacing(14)
        icona = Logo()
        riga.addWidget(icona)
        testo = QVBoxLayout()
        testo.setSpacing(1)
        nome = QLabel("tk-widget")
        nome.setObjectName("marchio")
        versione = QLabel(T("versione {0} · i riquadri del tuo computer", VERSION))
        versione.setObjectName("versione")
        testo.addWidget(nome)
        testo.addWidget(versione)
        riga.addLayout(testo, 1)
        pill = QLabel("FREE")
        pill.setObjectName("pill")
        riga.addWidget(pill, 0, Qt.AlignmentFlag.AlignVCenter)
        return testata

    # ------------------------------------------------------------ schede
    def _card_posizione(self):
        card = Card(T("Posizione sullo schermo"))

        lato = QComboBox()
        lato.addItems([T("A destra"), T("A sinistra")])
        lato.setCurrentIndex(0 if self.imp["lato"] != "sinistra" else 1)
        lato.currentIndexChanged.connect(lambda i: self._metti("lato", "destra" if i == 0 else "sinistra"))
        card.riga(T("Lato"), lato)

        schermi = QApplication.screens()
        if len(schermi) > 1:
            scelta = QComboBox()
            for i, schermo in enumerate(schermi):
                geometria = schermo.geometry()
                scelta.addItem(f"{i + 1} · {geometria.width()}×{geometria.height()}")
            scelta.setCurrentIndex(min(int(self.imp["schermo"] or 0), len(schermi) - 1))
            scelta.currentIndexChanged.connect(lambda i: self._metti("schermo", i))
            card.riga(T("Schermo"), scelta)

        self.s_larghezza = self._misura(card, T("Larghezza"), "larghezza", 240, 520, " px")
        self.s_opacita = self._misura(card, T("Trasparenza"), "opacita", 45, 100, "\u202f%" if LINGUA == "fr" else "%")
        self.s_margine = self._misura(card, T("Stacco dall'alto"), "margine_alto", 0, 200, " px")

        sopra = Interruttore(self.imp["sopra_le_finestre"])
        sopra.cambiato.connect(lambda v: self._metti("sopra_le_finestre", v))
        card.riga(T("Sempre in primo piano"), sopra, T("Resta visibile anche sopra le finestre aperte."))

        if IS_WIN:
            spazio = Interruttore(self.imp["riserva_spazio"])
            spazio.cambiato.connect(lambda v: self._metti("riserva_spazio", v))
            card.riga(T("Riserva il suo spazio"), spazio,
                      T("Come la barra di Windows: le finestre ingrandite si fermano prima e non "
                        "le finiscono sotto."))

        nascondi = Interruttore(self.imp["nascondi_da_sola"])
        nascondi.cambiato.connect(lambda v: self._metti("nascondi_da_sola", v))
        card.riga(T("Si ritira da sola"), nascondi,
                  T("Si nasconde sul bordo e torna avvicinando il mouse (esclude lo spazio riservato)."))

        self.colonna.addWidget(card)

    def _misura(self, card, etichetta, chiave, minimo, massimo, suffisso):
        """Riga con cursore e casella del numero: si può trascinare oppure scrivere il valore."""
        cursore = Cursore()
        cursore.setRange(minimo, massimo)
        cursore.setFixedWidth(170)
        cursore.setValue(int(self.imp[chiave] or 0))
        casella = QSpinBox()
        casella.setObjectName("numero")
        casella.setRange(minimo, massimo)
        casella.setSuffix(suffisso)
        casella.setValue(int(self.imp[chiave] or 0))
        casella.setFixedWidth(84)
        casella.setAlignment(Qt.AlignmentFlag.AlignCenter)
        casella.setKeyboardTracking(False)      # aspetta che finisca di scrivere

        def dal_cursore(valore):
            if casella.value() != valore:
                casella.blockSignals(True)
                casella.setValue(valore)
                casella.blockSignals(False)
            self._metti(chiave, valore)

        def dalla_casella(valore):
            if cursore.value() != valore:
                cursore.blockSignals(True)
                cursore.setValue(valore)
                cursore.blockSignals(False)
            self._metti(chiave, valore)

        cursore.valueChanged.connect(dal_cursore)
        casella.valueChanged.connect(dalla_casella)
        card.riga(etichetta, _affianca(cursore, casella))
        return cursore

    def _card_riquadri(self):
        card = Card(T("Riquadri"))
        self.lista = QVBoxLayout()
        self.lista.setSpacing(8)
        card.colonna.addLayout(self.lista)
        self._disegna_lista()
        self.colonna.addWidget(card)

    def _disegna_lista(self):
        while self.lista.count():
            voce = self.lista.takeAt(0)
            if voce.layout():
                _svuota(voce.layout())
            elif voce.widget():
                voce.widget().setParent(None)
        attivi = list(self.imp["riquadri"])
        ordine = attivi + [c for c in R.NOMI if c not in attivi]
        for chiave in ordine:
            acceso = chiave in attivi
            riga = QHBoxLayout()
            riga.setSpacing(8)
            nome = QLabel(R.NOMI[chiave])
            nome.setObjectName("campo")
            if not acceso:
                nome.setStyleSheet(f"color:{GRAY_500};")
            riga.addWidget(nome, 1)
            if acceso:
                libero = chiave in dict(self.imp["liberi"] or {})
                dove = QPushButton(T("in barra") if libero else T("sul desktop"))
                dove.setObjectName("dove")
                dove.setToolTip(T("Si può anche trascinare il riquadro fuori dalla barra con il mouse"))
                dove.clicked.connect(lambda _=False, c=chiave, l=libero: self._stacca(c, not l))
                riga.addWidget(dove)
                posizione = attivi.index(chiave)
                su = QPushButton("↑")
                su.setObjectName("mini")
                su.setEnabled(posizione > 0)
                su.clicked.connect(lambda _=False, c=chiave: self._sposta(c, -1))
                giu = QPushButton("↓")
                giu.setObjectName("mini")
                giu.setEnabled(posizione < len(attivi) - 1)
                giu.clicked.connect(lambda _=False, c=chiave: self._sposta(c, 1))
                riga.addWidget(su)
                riga.addWidget(giu)
            interruttore = Interruttore(acceso)
            interruttore.cambiato.connect(lambda v, c=chiave: self._mostra_riquadro(c, v))
            riga.addWidget(interruttore)
            self.lista.addLayout(riga)

    def _card_letture(self):
        card = Card(T("Letture"))
        scelta = QComboBox()
        valori = [0.5, 1.0, 2.0, 5.0]
        scelta.addItems([T("mezzo secondo"), T("ogni secondo"), T("ogni {0} secondi", 2), T("ogni {0} secondi", 5)])
        attuale = float(self.imp["intervallo"] or 1.0)
        scelta.setCurrentIndex(min(range(len(valori)), key=lambda i: abs(valori[i] - attuale)))
        scelta.currentIndexChanged.connect(lambda i: self._metti("intervallo", valori[i]))
        card.riga(T("Ogni quanto legge"), scelta, T("Più spesso = numeri più vivi, un filo di processore in più."))

        animazioni = Interruttore(self.imp["animazioni"])
        animazioni.cambiato.connect(lambda v: self._metti("animazioni", v))
        card.riga(T("Movimenti morbidi"), animazioni, T("Barre e anelli scivolano invece di saltare."))
        self.colonna.addWidget(card)

    def _card_lingua(self):
        """Lingua del programma: automatica (quella del sistema) oppure una a scelta, italiano in fondo."""
        from tkwidget import lingua
        card = Card(T("Lingua"))
        scelta = QComboBox()
        codici = ["auto"] + [c for c, _ in LINGUE]
        scelta.addItem(T("Automatica (lingua del sistema)"))
        for _codice, nome in LINGUE:
            scelta.addItem(nome)
        attuale = lingua.scelta()
        scelta.setCurrentIndex(codici.index(attuale) if attuale in codici else 0)
        self.e_lingua = QLabel("")
        self.e_lingua.hide()

        def cambia(i):
            codice = codici[i]
            self.imp["lingua"] = codice
            nuova = lingua.effettiva(codice)
            if nuova == LINGUA:
                self.e_lingua.hide()
                return
            # il messaggio nella lingua scelta: chi l'ha scelta la sa leggere
            self.e_lingua.setText(in_lingua("La nuova lingua si vede alla prossima apertura di tk-widget: "
                                            "chiudilo e riaprilo.", nuova))
            self.e_lingua.setStyleSheet(f"color:{ACCENT_D}; font-weight:600;")
            self.e_lingua.show()

        scelta.currentIndexChanged.connect(cambia)
        card.riga(T("Lingua del programma"), scelta, nota_oggetto=self.e_lingua)
        self.colonna.addWidget(card)

    def _card_avvio(self):
        card = Card(T("Avvio"))
        try:
            acceso = bool(avvio_automatico())
        except Exception:
            acceso = False
        self.i_avvio = Interruttore(acceso)
        self.i_avvio.cambiato.connect(self._avvio)
        if da_store():
            nota = T("La barra compare da sola a ogni accensione. Si può cambiare anche da "
                     "Impostazioni di Windows > App > Avvio.")
        else:
            nota = T("La barra compare da sola a ogni accensione.")
        self.e_avvio = QLabel(nota)
        card.riga(T("Parti con il computer"), self.i_avvio, nota_oggetto=self.e_avvio)
        self.colonna.addWidget(card)

    # ------------------------------------------------------------ aggiornamenti
    def _card_aggiornamenti(self):
        card = Card(T("Aggiornamenti"))
        if da_store():
            # Microsoft Store: gli aggiornamenti li installa lo Store, il programma non scarica niente
            versione = QLabel(VERSION)
            versione.setObjectName("campo")
            card.riga(T("Versione installata"), versione,
                      T("Gli aggiornamenti arrivano dal Microsoft Store, in automatico."))
            self.colonna.addWidget(card)
            return
        self.e_aggiornamento = QLabel(T("Hai la versione {0}.", VERSION))
        self.e_aggiornamento.setObjectName("nota")
        self.e_aggiornamento.setWordWrap(True)
        self.b_controlla = QPushButton(T("Controlla ora"))
        self.b_controlla.clicked.connect(lambda: self.controlla_aggiornamenti(a_mano=True))
        card.riga(T("Versione installata"), self.b_controlla, VERSION)
        card.colonna.addWidget(self.e_aggiornamento)

        self.avanzamento = QProgressBar()
        self.avanzamento.setTextVisible(False)
        self.avanzamento.setFixedHeight(8)
        self.avanzamento.hide()
        card.colonna.addWidget(self.avanzamento)

        self.b_installa = QPushButton(T("Scarica e installa"))
        self.b_installa.setObjectName("accento")
        self.b_installa.hide()
        self.b_installa.clicked.connect(self._installa)
        card.colonna.addWidget(self.b_installa)

        da_solo = Interruttore(self.imp["controlla_aggiornamenti"])
        da_solo.cambiato.connect(lambda v: self._metti("controlla_aggiornamenti", v))
        card.riga(T("Controlla da solo"), da_solo, T("Una volta al giorno, senza disturbarti: "
                                                     "te lo dice soltanto se c'è una versione nuova."))
        self.colonna.addWidget(card)

    def controlla_aggiornamenti(self, a_mano=False):
        """Chiede al sito se c'è una versione più nuova. In sottofondo, senza bloccare la finestra."""
        self.b_controlla.setEnabled(False)
        self.b_controlla.setText(T("Sto controllando…"))
        self._guarda = _Filo(updater.fetch_manifest)
        self._guarda.fatto.connect(lambda esito, errore: self._esito_controllo(esito, errore, a_mano))
        self._guarda.start()

    def _esito_controllo(self, manifest, errore, a_mano):
        self.b_controlla.setEnabled(True)
        self.b_controlla.setText(T("Controlla ora"))
        if errore or not manifest:
            self.e_aggiornamento.setText(_in_parole(errore))
            self.e_aggiornamento.setStyleSheet(f"color:{GRAY_500};")
            return
        self._manifest = manifest
        if not updater.is_newer(manifest.get("version", "")):
            self.e_aggiornamento.setText(T("Hai la versione {0}: è l'ultima. Tutto OK.", VERSION))
            self.e_aggiornamento.setStyleSheet("color:#16a34a;")
            self.b_installa.hide()
            return
        self._asset = updater.asset_for(manifest)
        nuova = manifest.get("version")
        if not self._asset:
            self.e_aggiornamento.setText(T("C'è la versione {0}, ma non per questo sistema.", nuova))
            return
        note = (manifest.get("notes") or "").strip()
        self.e_aggiornamento.setText(T("C'è la versione {0}.", nuova) + (" " + T("Novità: {0}", note) if note else ""))
        self.e_aggiornamento.setStyleSheet(f"color:{ACCENT_D}; font-weight:600;")
        if is_installed():
            self.b_installa.show()
        else:
            self.e_aggiornamento.setText(self.e_aggiornamento.text() + " " +
                                         T("(stai usando tk-widget dai sorgenti: l'aggiornamento "
                                           "automatico vale per il programma installato)"))

    def _installa(self):
        import os
        self.b_installa.setEnabled(False)
        self.avanzamento.show()
        destinazione = os.path.join(updater.download_dir(), os.path.basename(self._asset["url"]))

        def scarica():
            return updater.download(self._asset["url"], destinazione, self._asset.get("sha256"),
                                    progress=lambda fatto, totale: self._avanza(fatto, totale))

        self._scarico = _Filo(scarica)
        self._scarico.fatto.connect(self._scaricato)
        self._scarico.start()

    def _avanza(self, fatto, totale):
        if totale:
            self.avanzamento.setValue(int(100 * fatto / totale))

    def _scaricato(self, percorso, errore):
        self.avanzamento.hide()
        self.b_installa.setEnabled(True)
        if errore or not percorso:
            self.e_aggiornamento.setText(_in_parole(errore, T("Il file dell'aggiornamento non c'è più sul sito.")))
            return
        self.e_aggiornamento.setText(T("Sto installando: tk-widget si chiude e riparte da solo."))
        updater.apply_update(percorso, relaunch=True, new_version=self._manifest.get("version", ""))
        QTimer.singleShot(700, self.chiesta_chiusura.emit)

    # ------------------------------------------------------------ informazioni e crediti
    def _card_informazioni(self):
        card = Card(T("Informazioni"))
        testata = QHBoxLayout()
        testata.setSpacing(14)
        testata.addWidget(Logo())
        testo = QVBoxLayout()
        testo.setSpacing(2)
        nome = QLabel(f"tk-widget {VERSION}")
        nome.setStyleSheet(f"font-size:16px; font-weight:800; color:{NAVY};")
        autore = QLabel(T("di TecnikGeek — Pietro De Filippis, Webmaster UX/UI"))
        autore.setObjectName("nota")
        testo.addWidget(nome)
        testo.addWidget(autore)
        testata.addLayout(testo, 1)
        card.colonna.addLayout(testata)

        licenza = QLabel(T("Software libero con licenza AGPL-3.0: tutte le funzioni per tutti, "
                           "codice pubblico, nessuna chiave da comprare."))
        licenza.setObjectName("nota")
        licenza.setWordWrap(True)
        card.colonna.addWidget(licenza)

        bottoni = QHBoxLayout()
        bottoni.setSpacing(8)
        bottoni.setContentsMargins(0, 4, 0, 8)     # respiro sopra e sotto la fila di pulsanti
        for etichetta, indirizzo in ((T("Il mio sito"), AUTHOR_URL),
                                     (T("Scrivimi"), AUTHOR_URL + "/contatti"),
                                     (T("Codice sorgente"), URL_SORGENTE)):
            bottone = QPushButton(etichetta)
            bottone.clicked.connect(lambda _=False, u=indirizzo: _apri(u))
            bottoni.addWidget(bottone)
        if da_store():
            icona = QPushButton(T("Icona sul Desktop"))
            icona.clicked.connect(self._icona_desktop)
            bottoni.addWidget(icona)
        card.colonna.addLayout(bottoni)

        caffe = QFrame()
        caffe.setObjectName("caffe")
        dentro = QVBoxLayout(caffe)
        dentro.setContentsMargins(14, 12, 14, 12)
        dentro.setSpacing(8)
        invito = QLabel(T("Ti è utile? Offrimi un caffè"))
        invito.setStyleSheet("font-weight:800; color:#92400e;")
        spiega = QLabel(T("tk-widget resta gratis per tutti. Una donazione, se ti va, aiuta a tenerlo vivo."))
        spiega.setStyleSheet("color:#92400e; font-size:11px;")
        spiega.setWordWrap(True)
        offri = QPushButton(T("Offri un caffè"))
        offri.setObjectName("caffebtn")
        offri.clicked.connect(lambda: _apri(DONATION_URL))
        dentro.addWidget(invito)
        dentro.addWidget(spiega)
        dentro.addWidget(offri)
        card.colonna.addWidget(caffe)

        statistiche = Interruttore(bool(self.imp["statistiche"]))
        statistiche.cambiato.connect(lambda v: self._metti("statistiche", v))
        card.riga(T("Statistiche anonime"), statistiche,
                  T("Una volta al giorno manda solo nome, versione e sistema, con un codice casuale. "
                    "Niente dati tuoi."))
        self.colonna.addWidget(card)

    # ------------------------------------------------------------ azioni
    def _icona_desktop(self):
        from tkwidget import tk_icona_store
        try:
            tk_icona_store.crea("tk-widget", "tk-widget - barra con orologio, memoria e processore")
            testo = T("Icona creata sul Desktop.")
        except OSError:
            testo = T("Non riesco a creare l'icona sul Desktop: riprova, oppure apri il programma dal menu Start.")
        QMessageBox.information(self, APP_TITLE, testo)

    def _metti(self, chiave, valore):
        self.imp[chiave] = valore
        self.cambiato.emit()


    def _mostra_riquadro(self, chiave, acceso):
        attivi = list(self.imp["riquadri"])
        if acceso and chiave not in attivi:
            attivi.append(chiave)
        elif not acceso and chiave in attivi:
            attivi.remove(chiave)
        self.imp["riquadri"] = attivi
        self._disegna_lista()
        self.riquadri_cambiati.emit()

    def _stacca(self, chiave, sul_desktop):
        self.stacco_cambiato.emit(chiave, sul_desktop)
        self._disegna_lista()

    def _sposta(self, chiave, verso):
        attivi = list(self.imp["riquadri"])
        i = attivi.index(chiave)
        j = i + verso
        if 0 <= j < len(attivi):
            attivi[i], attivi[j] = attivi[j], attivi[i]
            self.imp["riquadri"] = attivi
            self._disegna_lista()
            self.riquadri_cambiati.emit()

    def _avvio(self, acceso):
        try:
            fatto = bool(avvio_automatico(bool(acceso)))
        except Exception:
            fatto = not acceso
        self.imp["avvio_automatico"] = fatto
        if fatto != bool(acceso):
            self.i_avvio.imposta(fatto)
            if da_store() and acceso:
                # spento dall'utente nelle impostazioni di Windows: solo lì si può riaccendere
                self.e_avvio.setText(T("L'avvio con il computer è spento nelle impostazioni di Windows: "
                                       "riaccendilo da Impostazioni > App > Avvio."))
                self.e_avvio.setStyleSheet(f"color:{ACCENT_D}; font-weight:600;")
                from tkwidget import avvio_store
                avvio_store.apri_impostazioni_windows()

    def dentro_lo_schermo(self):
        schermo = QApplication.primaryScreen().availableGeometry()
        altezza = min(760, int(schermo.height() * 0.9))
        self.resize(540, altezza)
        self.move(schermo.center().x() - 270, schermo.top() + max(20, (schermo.height() - altezza) // 2))

    def closeEvent(self, evento):
        evento.ignore()
        self.hide()


class Logo(QWidget):
    """Il segno di tk-widget: tre lastre con un anello che si riempie."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(44, 44)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0, 0, 44, 44)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(ACCENT))
        p.drawRoundedRect(rect, 13, 13)
        p.setBrush(QColor(255, 255, 255, 60))
        p.drawRoundedRect(QRectF(9, 9, 26, 7), 3.5, 3.5)
        p.setBrush(QColor(255, 255, 255, 230))
        p.drawRoundedRect(QRectF(9, 20, 26, 7), 3.5, 3.5)
        p.setBrush(QColor(255, 255, 255, 140))
        p.drawRoundedRect(QRectF(9, 31, 16, 5), 2.5, 2.5)
        p.end()


def _affianca(*comandi):
    contenitore = QWidget()
    riga = QHBoxLayout(contenitore)
    riga.setContentsMargins(0, 0, 0, 0)
    riga.setSpacing(10)
    for comando in comandi:
        riga.addWidget(comando)
    return contenitore


def _svuota(layout):
    while layout.count():
        voce = layout.takeAt(0)
        if voce.widget():
            voce.widget().setParent(None)
        elif voce.layout():
            _svuota(voce.layout())


def _apri(url):
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtCore import QUrl
    QDesktopServices.openUrl(QUrl(url))
