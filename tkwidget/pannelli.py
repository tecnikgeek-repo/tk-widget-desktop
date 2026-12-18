"""Quello che succede quando si fa clic su un riquadro.

Ogni riquadro apre il suo pannellino di vetro: l'orologio mostra il calendario, la memoria la libera
davvero, i dischi si aprono in una cartella, i programmi portano a Gestione attività. Il pannello si
chiude da solo appena si clicca altrove.
"""
import calendar
import os
import subprocess
import sys
import time

from PySide6.QtCore import QPoint, QRectF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget)

from tkwidget import grafica as g
from tkwidget.lingua import CINESE_CSS, T, data, decimale, giorni_brevi, giorno_e_mese, mese_e_anno
from tkwidget.lingua import UNITA
from tkwidget.util import IS_LINUX, IS_MAC, IS_WIN, durata, misura, velocita

STILE = """
QWidget { color:#e2e8f0; font-family:"Segoe UI",@CINESE@"Inter","Helvetica Neue",sans-serif; font-size:12px; }
QLabel#titolo { color:#f1f5f9; font-size:15px; font-weight:700; }
QLabel#nota { color:#94a3b8; font-size:11px; }
QLabel#campo { color:#94a3b8; font-size:11px; }
QLabel#valore { color:#f1f5f9; font-size:12px; font-weight:700; }
QLabel#grande { color:#f1f5f9; font-size:22px; font-weight:300; }
QPushButton { background:rgba(255,255,255,20); border:1px solid rgba(255,255,255,30);
              border-radius:9px; padding:7px 14px; color:#e2e8f0; font-weight:600; }
QPushButton:hover { background:rgba(255,255,255,38); }
QPushButton#accento { background:#7c3aed;
                      border:0; color:#fff; font-weight:800; }
QPushButton#accento:hover { background:#6d28d9; }
QPushButton:disabled { color:#64748b; background:rgba(255,255,255,12); }
""".replace("@CINESE@", CINESE_CSS)


# ------------------------------------------------------------------ pezzi riusabili
class Barretta(QWidget):
    def __init__(self, valore, tinta, parent=None):
        super().__init__(parent)
        self.valore = valore
        self.tinta = tinta
        self.setFixedHeight(6)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g.barra(p, QRectF(0, 0, self.width(), 6), self.valore, self.tinta)
        p.end()


def riga(etichetta, valore, colore=None):
    fuori = QWidget()
    linea = QHBoxLayout(fuori)
    linea.setContentsMargins(0, 0, 0, 0)
    sinistra = QLabel(etichetta)
    sinistra.setObjectName("campo")
    destra = QLabel(valore)
    destra.setObjectName("valore")
    if colore:
        destra.setStyleSheet(f"color:{colore};")
    destra.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    linea.addWidget(sinistra)
    linea.addStretch(1)
    linea.addWidget(destra)
    return fuori


class MiniCalendario(QWidget):
    """Calendario del mese disegnato a mano, con oggi in evidenza."""

    def __init__(self, parent=None):
        super().__init__(parent)
        oggi = time.localtime()
        self.anno, self.mese = oggi.tm_year, oggi.tm_mon
        self.setMinimumHeight(190)

    def scorri(self, quanti):
        mese = self.mese + quanti
        self.anno += (mese - 1) // 12
        self.mese = (mese - 1) % 12 + 1
        self.update()
        genitore = self.parent()
        while genitore is not None and not hasattr(genitore, "intestazione_calendario"):
            genitore = genitore.parent()
        if genitore:
            genitore.intestazione_calendario()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        oggi = time.localtime()
        larghezza = self.width() / 7
        alta = 26
        for i, nome in enumerate(giorni_brevi()):
            g.scrivi(p, larghezza * i + larghezza / 2, 14, nome, 10, 800,
                     g.velato(g.TESTO_3, 230), "centro", 0.6)
        settimane = calendar.Calendar(firstweekday=0).monthdayscalendar(self.anno, self.mese)
        for r, settimana in enumerate(settimane):
            for c, giorno in enumerate(settimana):
                if not giorno:
                    continue
                centro_x = larghezza * c + larghezza / 2
                centro_y = 26 + alta * r + alta / 2
                e_oggi = (giorno == oggi.tm_mday and self.mese == oggi.tm_mon and self.anno == oggi.tm_year)
                if e_oggi:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(g.VIOLA)
                    p.drawEllipse(QPoint(int(centro_x), int(centro_y - 4)), 13, 13)
                colore = QColor("#ffffff") if e_oggi else (
                    g.velato(g.TESTO_2, 180) if c >= 5 else g.TESTO)
                g.scrivi(p, centro_x, centro_y, str(giorno), 12, 800 if e_oggi else 500, colore, "centro")
        p.end()


# ------------------------------------------------------------------ il pannello
class Pannello(QWidget):
    """Finestrella a comparsa, nello stesso vetro dei riquadri."""

    def __init__(self, titolo, tinta, larghezza=340, parent=None):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.tinta = tinta
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(STILE)
        self.setFixedWidth(larghezza)
        fuori = QVBoxLayout(self)
        fuori.setContentsMargins(18, 16, 18, 16)
        fuori.setSpacing(10)
        self.titolo = QLabel(titolo)
        self.titolo.setObjectName("titolo")
        fuori.addWidget(self.titolo)
        self.corpo = QVBoxLayout()
        self.corpo.setSpacing(9)
        fuori.addLayout(self.corpo)

    def aggiungi(self, widget):
        self.corpo.addWidget(widget)
        return widget

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g.vetro(p, QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 16, self.tinta, 1.18)
        p.end()

    def alta_giusta(self):
        """Alta quanto serve ai testi: adjustSize() si ferma a due terzi dello schermo e li taglierebbe."""
        self.ensurePolished()
        self.layout().activate()
        self.resize(self.width(), self.layout().totalHeightForWidth(self.width()))

    def mostra_vicino(self, riquadro):
        """Si apre accanto al riquadro, dalla parte dove c'è posto."""
        self.alta_giusta()
        schermo = (QApplication.screenAt(riquadro.mapToGlobal(QPoint(0, 0))) or
                   QApplication.primaryScreen()).availableGeometry()
        alto_sinistra = riquadro.mapToGlobal(QPoint(0, 0))
        x = alto_sinistra.x() - self.width() - 12
        if x < schermo.left() + 6:
            x = alto_sinistra.x() + riquadro.width() + 12
        x = min(max(x, schermo.left() + 6), schermo.right() - self.width() - 6)
        y = min(max(alto_sinistra.y(), schermo.top() + 6), schermo.bottom() - self.height() - 6)
        self.move(x, y)
        self.show()


# ------------------------------------------------------------------ liberare la memoria
class Liberatore(QThread):
    """Chiede a Windows di restituire la memoria che i programmi tengono da parte senza usarla."""
    finito = Signal(int, int)       # byte liberati, programmi toccati

    def run(self):
        import psutil
        prima = psutil.virtual_memory().used
        toccati = 0
        if IS_WIN:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            DIRITTI = 0x0100 | 0x1000        # PROCESS_SET_QUOTA | PROCESS_QUERY_LIMITED_INFORMATION
            meno_uno = ctypes.c_size_t(-1)
            for pid in psutil.pids():
                presa = kernel32.OpenProcess(DIRITTI, False, pid)
                if not presa:
                    continue
                try:
                    if kernel32.SetProcessWorkingSetSizeEx(presa, meno_uno, meno_uno, 0):
                        toccati += 1
                finally:
                    kernel32.CloseHandle(presa)
        time.sleep(1.2)
        dopo = psutil.virtual_memory().used
        self.finito.emit(max(0, prima - dopo), toccati)


# ------------------------------------------------------------------ contenuti
def _apri_cartella(percorso):
    try:
        if IS_WIN:
            os.startfile(percorso)
        elif IS_MAC:
            subprocess.Popen(["open", percorso])
        else:
            subprocess.Popen(["xdg-open", percorso])
    except OSError:
        pass


def _gestione_attivita():
    try:
        if IS_WIN:
            subprocess.Popen(["taskmgr.exe"], creationflags=0x08000000)
        elif IS_MAC:
            subprocess.Popen(["open", "-a", "Activity Monitor"])
        else:
            for programma in ("gnome-system-monitor", "ksysguard", "xterm -e top"):
                try:
                    subprocess.Popen(programma.split())
                    break
                except OSError:
                    continue
    except OSError:
        pass


def _orologio(pannello, _stato):
    adesso = time.localtime()
    testata = QWidget()
    linea = QHBoxLayout(testata)
    linea.setContentsMargins(0, 0, 0, 0)
    indietro = QPushButton("‹")
    avanti = QPushButton("›")
    for pulsante in (indietro, avanti):
        pulsante.setFixedWidth(34)
    mese = QLabel()
    mese.setObjectName("valore")
    mese.setAlignment(Qt.AlignmentFlag.AlignCenter)
    linea.addWidget(indietro)
    linea.addWidget(mese, 1)
    linea.addWidget(avanti)
    pannello.aggiungi(testata)

    calendario = MiniCalendario()
    pannello.aggiungi(calendario)

    def intestazione():
        mese.setText(mese_e_anno(calendario.mese, calendario.anno))
    pannello.intestazione_calendario = intestazione
    intestazione()
    indietro.clicked.connect(lambda: calendario.scorri(-1))
    avanti.clicked.connect(lambda: calendario.scorri(1))

    pannello.aggiungi(riga(T("Oggi"), giorno_e_mese(adesso, anno=True)))
    pannello.aggiungi(riga(T("Settimana"), T("numero {0}", time.strftime('%V', adesso))))
    fuso = time.strftime("%Z", adesso)
    if fuso:
        pannello.aggiungi(riga(T("Fuso orario"), fuso))


def _memoria(pannello, stato):
    memoria = stato.get("memoria", {})
    grande = QLabel(T("{0}% in uso", f"{memoria.get('percento', 0):.0f}"))
    grande.setObjectName("grande")
    pannello.aggiungi(grande)
    pannello.aggiungi(Barretta(memoria.get("percento", 0), g.VIOLA))
    pannello.aggiungi(riga(T("Usata"), misura(memoria.get("usata", 0))))
    pannello.aggiungi(riga(T("Libera"), misura(memoria.get("disponibile", 0))))
    pannello.aggiungi(riga(T("Totale"), misura(memoria.get("totale", 0))))
    if memoria.get("scambio_totale"):
        pannello.aggiungi(riga(T("File di scambio"),
                               f"{misura(memoria.get('scambio_usato', 0))} / "
                               f"{misura(memoria.get('scambio_totale', 0))}"))

    voraci = stato.get("processi", {}).get("memoria", [])[:4]
    if voraci:
        titolo = QLabel(T("CHI NE USA DI PIÙ"))
        titolo.setObjectName("campo")
        pannello.aggiungi(titolo)
        for voce in voraci:
            pannello.aggiungi(riga(voce["nome"], misura(voce["memoria"])))

    if not IS_WIN:
        return
    esito = QLabel(T("Rimette in circolo la memoria che i programmi tengono da parte "
                     "senza usarla. Non chiude niente."))
    esito.setObjectName("nota")
    esito.setWordWrap(True)
    pannello.aggiungi(esito)
    bottone = QPushButton(T("Libera la memoria"))
    bottone.setObjectName("accento")
    pannello.aggiungi(bottone)

    def libera():
        bottone.setEnabled(False)
        bottone.setText(T("Sto liberando…"))
        pannello._liberatore = Liberatore(pannello)
        pannello._liberatore.finito.connect(mostra_esito)
        pannello._liberatore.start()

    def mostra_esito(liberati, toccati):
        bottone.setText(T("Libera la memoria"))
        bottone.setEnabled(True)
        if liberati > 0:
            esito.setText(T("Liberati {0} su {1} programmi.", misura(liberati), toccati))
            esito.setStyleSheet("color:#34d399;")
        else:
            esito.setText(T("Controllati {0} programmi: non c'era niente da recuperare. Tutto OK.", toccati))
            esito.setStyleSheet("color:#94a3b8;")
        pannello.alta_giusta()

    bottone.clicked.connect(libera)


def _processore(pannello, stato):
    cpu = stato.get("cpu", {})
    grande = QLabel(T("{0}% in uso", f"{cpu.get('uso', 0):.0f}"))
    grande.setObjectName("grande")
    pannello.aggiungi(grande)
    pannello.aggiungi(riga(T("Processore"), cpu.get("nome", "—")))
    pannello.aggiungi(riga(T("Frequenza"), T("{0} GHz", decimale(f"{(cpu.get('mhz') or 0) / 1000:.2f}"))))
    pannello.aggiungi(riga(T("Nuclei"), T("{0} fisici · {1} thread", cpu.get('fisici', 0), cpu.get('logici', 0))))
    if cpu.get("gradi"):
        pannello.aggiungi(riga(T("Temperatura"), f"{cpu['gradi']:.0f}°"))
    titolo = QLabel(T("NUCLEI"))
    titolo.setObjectName("campo")
    pannello.aggiungi(titolo)
    for i, valore in enumerate(cpu.get("core", [])):
        fuori = QWidget()
        linea = QHBoxLayout(fuori)
        linea.setContentsMargins(0, 0, 0, 0)
        linea.setSpacing(10)
        nome = QLabel(f"{i + 1}")
        nome.setObjectName("campo")
        nome.setFixedWidth(16)
        barra = Barretta(valore, g.BLU)
        percento = QLabel(f"{valore:.0f}%")
        percento.setObjectName("valore")
        percento.setFixedWidth(40)
        percento.setAlignment(Qt.AlignmentFlag.AlignRight)
        linea.addWidget(nome)
        linea.addWidget(barra, 1)
        linea.addWidget(percento)
        pannello.aggiungi(fuori)
    bottone = QPushButton(T("Apri Gestione attività"))
    bottone.clicked.connect(_gestione_attivita)
    pannello.aggiungi(bottone)


def _dischi(pannello, stato):
    for disco in stato.get("dischi", []):
        pannello.aggiungi(riga(disco["nome"], T("{0} liberi su {1}", misura(disco['totale'] - disco['usato']),
                                                misura(disco['totale']))))
        pannello.aggiungi(Barretta(disco["percento"], g.colore_carico(disco["percento"], g.CIANO)))
        bottone = QPushButton(T("Apri {0}", disco["nome"]))
        bottone.clicked.connect(lambda _=False, p=disco["percorso"]: _apri_cartella(p))
        pannello.aggiungi(bottone)
    io = stato.get("disco_io", {})
    pannello.aggiungi(riga(T("Lettura"), velocita(io.get("lettura", 0))))
    pannello.aggiungi(riga(T("Scrittura"), velocita(io.get("scrittura", 0))))


def _rete(pannello, stato):
    import psutil
    rete = stato.get("rete", {})
    pannello.aggiungi(riga(T("In arrivo"), velocita(rete.get("giu", 0)), "#34d399"))
    pannello.aggiungi(riga(T("In uscita"), velocita(rete.get("su", 0)), "#38bdf8"))
    pannello.aggiungi(riga(T("Scaricati"), misura(rete.get("giu_totale", 0))))
    pannello.aggiungi(riga(T("Inviati"), misura(rete.get("su_totale", 0))))
    titolo = QLabel(T("SCHEDE DI RETE"))
    titolo.setObjectName("campo")
    pannello.aggiungi(titolo)
    try:
        stati = psutil.net_if_stats()
        for nome, indirizzi in psutil.net_if_addrs().items():
            if nome.lower().startswith("loopback") or nome == "lo":
                continue
            if nome in stati and not stati[nome].isup:
                continue
            ip = next((i.address for i in indirizzi if getattr(i.family, "name", "") == "AF_INET"), None)
            if ip:
                pannello.aggiungi(riga(nome, ip))
    except Exception:
        pass


def _programmi(pannello, stato):
    processi = stato.get("processi", {})
    pannello.aggiungi(riga(T("Programmi attivi"), str(processi.get("quanti", 0))))
    titolo = QLabel(T("PIÙ ESIGENTI"))
    titolo.setObjectName("campo")
    pannello.aggiungi(titolo)
    for voce in processi.get("cpu", [])[:5]:
        pannello.aggiungi(riga(voce["nome"], decimale(f"{voce['cpu']:.1f}%") + "  ·  " + misura(voce['memoria'])))
    bottone = QPushButton(T("Apri Gestione attività"))
    bottone.setObjectName("accento")
    bottone.clicked.connect(_gestione_attivita)
    pannello.aggiungi(bottone)


def _scheda_video(pannello, stato):
    gpu = stato.get("sistema", {}).get("gpu") or {}
    pannello.aggiungi(riga(T("Scheda"), gpu.get("nome", "—")))
    pannello.aggiungi(riga(T("Uso"), f"{gpu.get('uso', 0):.0f}%"))
    pannello.aggiungi(riga(T("Memoria"), f"{gpu.get('usata_mb', 0):.0f} / {gpu.get('totale_mb', 0):.0f} "
                                         + UNITA[2]))
    if gpu.get("gradi"):
        pannello.aggiungi(riga(T("Temperatura"), f"{gpu['gradi']:.0f}°"))


def _sistema(pannello, stato):
    import platform

    import psutil
    sistema = stato.get("sistema", {})
    pannello.aggiungi(riga(T("Computer"), sistema.get("computer", "—")))
    pannello.aggiungi(riga(T("Sistema"), sistema.get("sistema", "—")))
    pannello.aggiungi(riga(T("Versione"), platform.version()))
    pannello.aggiungi(riga(T("Processore"), stato.get("cpu", {}).get("nome", "—")))
    pannello.aggiungi(riga(T("Memoria"), misura(stato.get("memoria", {}).get("totale", 0))))
    pannello.aggiungi(riga(T("Acceso da"), durata(sistema.get("acceso_da", 0))))
    acceso = time.localtime(psutil.boot_time())
    pannello.aggiungi(riga(T("Acceso il"), T("{0} alle {1}", data(acceso), time.strftime("%H:%M", acceso))))
    batteria = sistema.get("batteria")
    if batteria:
        pannello.aggiungi(riga(T("Batteria"), f"{batteria['percento']:.0f}%"
                                              + (" " + T("in carica") if batteria["collegata"] else "")))
    if IS_WIN:
        bottone = QPushButton(T("Informazioni su Windows"))
        bottone.clicked.connect(lambda: subprocess.Popen(["winver.exe"], creationflags=0x08000000))
        pannello.aggiungi(bottone)


CONTENUTI = {"orologio": (T("Calendario"), g.VIOLA, _orologio),
             "cpu": (T("Processore"), g.BLU, _processore),
             "memoria": (T("Memoria"), g.VIOLA, _memoria),
             "dischi": (T("Dischi"), g.CIANO, _dischi),
             "rete": (T("Rete"), g.VERDE, _rete),
             "processi": (T("Programmi"), g.AMBRA, _programmi),
             "gpu": (T("Scheda video"), g.ROSA, _scheda_video),
             "sistema": (T("Sistema"), g.VIOLA_C, _sistema)}


def apri(chiave, stato, riquadro):
    """Costruisce e mostra il pannello del riquadro su cui si è cliccato."""
    if chiave not in CONTENUTI:
        return None
    titolo, tinta, riempi = CONTENUTI[chiave]
    pannello = Pannello(titolo, tinta)
    riempi(pannello, stato or {})
    pannello.mostra_vicino(riquadro)
    return pannello
