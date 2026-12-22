"""Avvio di tk-widget: la barra, l'icona vicino all'orologio e il filo che porta le letture ai riquadri."""
import os
import sys
import time

from PySide6.QtCore import QPoint, QRectF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from tkwidget import APP_TITLE, VERSION
from tkwidget import pannelli
from tkwidget import tk_licenza
from tkwidget import updater
from tkwidget import riquadri as R
from tkwidget.barra import Barra
from tkwidget.finestrella import Finestrella
from tkwidget.impostazioni import FinestraImpostazioni
from tkwidget.lingua import LINGUA, QT, T
from tkwidget.sensori import Campionatore
from tkwidget.store import da_store
from tkwidget.util import (IS_WIN, Impostazioni, asset, avvio_automatico, data_dir,
                           installa_voce_menu)


def icona_del_programma():
    """L'icona vera (file .ico) se c'è, altrimenti quella disegnata."""
    percorso = asset("tk-widget.ico")
    if os.path.isfile(percorso):
        icona = QIcon(percorso)
        if not icona.isNull():
            return icona
    return icona_vassoio()


def icona_vassoio(misura=64):
    """Icona del programma."""
    from tkwidget.icona_app import immagine
    return QIcon(QPixmap.fromImage(immagine(misura)))


class Programma:
    """Tiene insieme barra, impostazioni, campionatore e icona del vassoio."""

    def __init__(self, app):
        self.app = app
        self.imp = Impostazioni()
        self.barra = Barra(self.imp)
        self.finestra_imp = None
        self.finestrelle = {}
        self.pannello = None
        self.barra.stacca_richiesto.connect(self.stacca)
        self.barra.riquadro_toccato.connect(self.apri_pannello)

        self.campionatore = Campionatore(self.imp["intervallo"], self.imp["riquadri"])
        self.campionatore.letto.connect(self.nuovi_dati)
        self.campionatore.start()

        self._quando = time.monotonic()
        self.battito = QTimer()
        self.battito.setInterval(50)
        self.battito.timeout.connect(self._battito)
        self.battito.start()

        self.barra.chiesto_impostazioni.connect(self.apri_impostazioni)
        self.barra.chiesta_chiusura.connect(self.esci)

        # lo schermo può cambiare: risoluzione, monitor attaccato o staccato, barra di Windows spostata
        app.screenAdded.connect(lambda _s: self.risistema())
        app.screenRemoved.connect(lambda _s: self.risistema())
        app.primaryScreenChanged.connect(lambda _s: self.risistema())
        for schermo in app.screens():
            schermo.geometryChanged.connect(lambda _g: self.risistema())
            schermo.availableGeometryChanged.connect(lambda _g: self.risistema())
        self._ritardo = QTimer()
        self._ritardo.setSingleShot(True)
        self._ritardo.setInterval(400)
        self._ritardo.timeout.connect(self._risistema_adesso)

        self.licenza = tk_licenza.Licenza(APP_TITLE, VERSION, data_dir())
        if self.imp["statistiche"]:
            self.licenza.imposta_statistiche(True)
            self.licenza.avvia()

        self.vassoio = QSystemTrayIcon(icona_del_programma(), app)
        self.vassoio.setToolTip(f"{APP_TITLE} {VERSION}")
        self.vassoio.setContextMenu(self._menu())
        self.vassoio.activated.connect(self._clic_vassoio)
        self.vassoio.messageClicked.connect(self.apri_impostazioni)
        self.vassoio.show()

        QTimer.singleShot(25000, self.guarda_se_c_e_una_versione_nuova)

    # ------------------------------------------------------------ aggiornamenti
    def guarda_se_c_e_una_versione_nuova(self):
        """Una volta al giorno, in silenzio: si fa vivo solo se c'è davvero una versione nuova.
        Nella versione del Microsoft Store gli aggiornamenti li porta lo Store: qui non si controlla niente."""
        if da_store() or not self.imp["controlla_aggiornamenti"]:
            return
        if time.time() - float(self.imp["ultimo_controllo"] or 0) < 86400:
            return
        self.imp["ultimo_controllo"] = time.time()
        self._filo_aggiornamenti = _FiloSemplice(updater.fetch_manifest)
        self._filo_aggiornamenti.fatto.connect(self._esito_aggiornamenti)
        self._filo_aggiornamenti.start()

    def _esito_aggiornamenti(self, manifest, _errore):
        if not manifest or not updater.is_newer(manifest.get("version", "")):
            return
        self.vassoio.showMessage("tk-widget", T("C'è la versione {0}: apri le impostazioni per installarla.",
                                                manifest["version"]),
                                 icona_vassoio(), 8000)

    # ------------------------------------------------------------ menu del vassoio
    def _menu(self):
        menu = QMenu()
        menu.setStyleSheet("""
            QMenu { background:#0f172a; color:#e2e8f0; border:1px solid rgba(255,255,255,30);
                    border-radius:10px; padding:6px; }
            QMenu::item { padding:7px 18px; border-radius:7px; }
            QMenu::item:selected { background:#8b5cf6; color:#fff; }
            QMenu::separator { height:1px; background:rgba(255,255,255,24); margin:5px 8px; }
        """)
        self.a_mostra = QAction(T("Nascondi la barra"), menu)
        self.a_mostra.triggered.connect(self.mostra_o_nascondi)
        menu.addAction(self.a_mostra)
        menu.addAction(QAction(T("Impostazioni…"), menu, triggered=self.apri_impostazioni))
        menu.addAction(QAction(T("Dall'altro lato"), menu, triggered=self.barra._cambia_lato))
        menu.addSeparator()
        self.a_avvio = QAction(T("Parti con il computer"), menu)
        self.a_avvio.setCheckable(True)
        try:
            self.a_avvio.setChecked(bool(avvio_automatico()))
        except Exception:
            self.a_avvio.setEnabled(False)
        self.a_avvio.triggered.connect(self._avvio)
        menu.addAction(self.a_avvio)
        menu.addSeparator()
        menu.addAction(QAction(T("Esci"), menu, triggered=self.esci))
        return menu

    def _clic_vassoio(self, motivo):
        if motivo in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self.mostra_o_nascondi()

    def _avvio(self, acceso):
        try:
            fatto = avvio_automatico(bool(acceso))
            self.imp["avvio_automatico"] = bool(fatto)
            if acceso and not fatto:
                # Microsoft Store: l'utente l'ha spento dalle impostazioni di Windows, solo lì si riaccende
                self.a_avvio.setChecked(False)
                self.vassoio.showMessage("tk-widget", T("L'avvio con il computer è spento nelle impostazioni "
                                                        "di Windows: riaccendilo da Impostazioni > App > Avvio."),
                                         icona_vassoio(), 8000)
                from tkwidget import avvio_store
                avvio_store.apri_impostazioni_windows()
        except Exception:
            self.a_avvio.setChecked(not acceso)

    # ------------------------------------------------------------ azioni
    def mostra_o_nascondi(self):
        nascosta = self.barra.isVisible() or any(f.isVisible() for f in self.finestrelle.values())
        if nascosta:
            self.barra.spazio.lascia()
            self.barra.hide()
            for finestrella in self.finestrelle.values():
                finestrella.hide()
            self.a_mostra.setText(T("Mostra i riquadri"))
        else:
            for finestrella in self.finestrelle.values():
                finestrella.show()
            self.sistema_barra()
            self.a_mostra.setText(T("Nascondi i riquadri"))

    # ------------------------------------------------------------ riquadri liberi sul desktop
    def crea_finestrelle(self):
        """Una finestrella per ogni riquadro staccato, e via quelle che non servono più."""
        liberi = dict(self.imp["liberi"] or {})
        attivi = list(self.imp["riquadri"])
        for chiave in list(self.finestrelle):
            if chiave not in liberi or chiave not in attivi:
                finestrella = self.finestrelle.pop(chiave)
                finestrella.close()
                finestrella.deleteLater()
        for chiave in liberi:
            if chiave in self.finestrelle or chiave not in attivi or chiave not in R.TIPI:
                continue
            finestrella = Finestrella(chiave, self.imp, self.barra)
            finestrella.rientrata.connect(self.riattacca)
            finestrella.chiesto_impostazioni.connect(self.apri_impostazioni)
            finestrella.chiesta_chiusura.connect(self.togli_riquadro)
            finestrella.riquadro.stacca_richiesto.connect(lambda *_: None)
            finestrella.riquadro.attivato.connect(
                lambda c, f=finestrella: self.apri_pannello(c, f.riquadro))
            if self.campionatore._stato:
                finestrella.nuovi_dati(self.campionatore._stato)
            finestrella.sistemati()
            if self.barra.isVisible() or self.finestrelle:
                finestrella.show()
            self.finestrelle[chiave] = finestrella

    def stacca(self, chiave, punto_afferrato):
        """Il riquadro è stato trascinato fuori dalla barra: diventa una finestrella che segue il mouse."""
        riquadro = next((r for r in self.barra.riquadri if r.CHIAVE == chiave), None)
        if riquadro is None:
            return
        posizione = riquadro.mapToGlobal(QPoint(0, 0))
        liberi = dict(self.imp["liberi"] or {})
        liberi[chiave] = {"x": posizione.x(), "y": posizione.y(), "larghezza": riquadro.width()}
        self.imp["liberi"] = liberi
        self.barra.costruisci_riquadri()
        self.crea_finestrelle()
        finestrella = self.finestrelle.get(chiave)
        if finestrella:
            finestrella.show()
            finestrella.raise_()
            finestrella.prendi_al_volo(punto_afferrato)
        self.sistema_barra()

    def riattacca(self, chiave):
        """Il riquadro torna nella barra, al suo posto nell'ordine."""
        liberi = dict(self.imp["liberi"] or {})
        liberi.pop(chiave, None)
        self.imp["liberi"] = liberi
        self.crea_finestrelle()
        self.barra.costruisci_riquadri()
        if self.campionatore._stato:
            self.barra.nuovi_dati(self.campionatore._stato)
        self.sistema_barra()

    def _stacco_dalle_impostazioni(self, chiave, sul_desktop):
        """Stesso effetto del trascinamento, ma deciso dalle impostazioni."""
        if not sul_desktop:
            self.riattacca(chiave)
            return
        schermo = self.app.primaryScreen().availableGeometry()
        gia_fuori = len(self.imp["liberi"] or {})
        liberi = dict(self.imp["liberi"] or {})
        liberi[chiave] = {"x": schermo.left() + 60 + 30 * gia_fuori,
                          "y": schermo.top() + 60 + 30 * gia_fuori,
                          "larghezza": max(220, int(self.imp["larghezza"]) - 24)}
        self.imp["liberi"] = liberi
        self.crea_finestrelle()
        self.barra.costruisci_riquadri()
        if self.campionatore._stato:
            self.nuovi_dati(self.campionatore._stato)
        for finestrella in self.finestrelle.values():
            finestrella.show()
        self.sistema_barra()

    def togli_riquadro(self, chiave):
        self.imp["riquadri"] = [c for c in self.imp["riquadri"] if c != chiave]
        self._riquadri_cambiati()

    def sistema_barra(self):
        """Senza riquadri la barra non ha motivo di esserci (e non deve tenere occupato il bordo)."""
        if self.barra.ha_riquadri():
            if not self.barra.isVisible():
                self.barra.show()
            self.barra.sistemati()
        else:
            self.barra.spazio.lascia()
            self.barra.hide()

    def nuovi_dati(self, stato):
        self.barra.nuovi_dati(stato)
        for finestrella in self.finestrelle.values():
            finestrella.nuovi_dati(stato)

    def apri_pannello(self, chiave, riquadro):
        """Clic su un riquadro: si apre il suo pannello (calendario, memoria da liberare, dettagli…)."""
        if self.pannello is not None:
            self.pannello.close()
            self.pannello.deleteLater()
        self.pannello = pannelli.apri(chiave, self.campionatore._stato, riquadro)

    def fatti_vedere(self):
        """Qualcuno ha riavviato tk-widget mentre era già acceso: si mostra quello che c'è già."""
        if not self.barra.isVisible():
            self.mostra_o_nascondi()
        else:
            self.barra.ritira(False)
            self.barra.raise_()

    def apri_impostazioni(self):
        if self.finestra_imp is None:
            self.finestra_imp = FinestraImpostazioni(self.imp)
            self.finestra_imp.setWindowIcon(icona_del_programma())
            self.finestra_imp.cambiato.connect(self._cambiato)
            self.finestra_imp.riquadri_cambiati.connect(self._riquadri_cambiati)
            self.finestra_imp.stacco_cambiato.connect(self._stacco_dalle_impostazioni)
        self.finestra_imp.show()
        self.finestra_imp.raise_()
        self.finestra_imp.activateWindow()

    def _cambiato(self):
        self.campionatore.cambia_intervallo(self.imp["intervallo"])
        self.barra.spazio.lascia()
        self.barra.applica_impostazioni()
        if self.imp["nascondi_da_sola"] is False and self.barra.ritirata:
            self.barra.ritira(False)
        self.licenza.imposta_statistiche(bool(self.imp["statistiche"]))
        for finestrella in self.finestrelle.values():
            finestrella.aggiorna_bandiere()
            finestrella.show()
        self.sistema_barra()

    def _riquadri_cambiati(self):
        self.campionatore.cambia_riquadri(self.imp["riquadri"])
        self.crea_finestrelle()
        self.barra.costruisci_riquadri()
        if self.campionatore._stato:
            self.nuovi_dati(self.campionatore._stato)
        self.sistema_barra()

    def risistema(self):
        """Lo schermo è cambiato: si aspetta un attimo che Windows finisca, poi ci si rimette a posto."""
        self._ritardo.start()

    def _risistema_adesso(self):
        if not self.barra.isVisible() or self.barra._sta_sistemando:
            return      # il cambio l'abbiamo provocato noi riservando lo spazio: non si ricomincia
        self.barra.sistemati()

    def _battito(self):
        adesso = time.monotonic()
        dt = adesso - self._quando
        self._quando = adesso
        if self.barra.isVisible():
            self.barra.anima(dt)
        if self.finestrelle:
            acceso = bool(self.imp["animazioni"])
            secondo = int(adesso)
            cambiato = secondo != getattr(self, "_secondo_libere", -1)
            self._secondo_libere = secondo
            for finestrella in self.finestrelle.values():
                if finestrella.isVisible():
                    finestrella.anima(dt, acceso, cambiato)

    def esci(self):
        self.battito.stop()
        self.campionatore.ferma()
        self.campionatore.wait(2500)
        if self.pannello is not None:
            self.pannello.close()
        for finestrella in list(self.finestrelle.values()):
            finestrella.close()
        self.barra.spazio.lascia()
        self.barra.close()
        self.app.quit()


def _foto(percorso, larghezza=320, vere=False, altezza=1000, testata=True):
    """Fotografia della barra: con dati finti per guardare la grafica, oppure con le letture vere."""
    from tkwidget.prova import stato_finto
    app = QApplication.instance() or QApplication(sys.argv)
    imp = Impostazioni()
    imp.dati["larghezza"] = larghezza
    imp.dati["riserva_spazio"] = False
    if not os.path.isfile(imp.percorso):      # con un file di impostazioni si rispetta quello che dice
        imp.dati["riquadri"] = ["orologio", "cpu", "memoria", "dischi", "rete", "processi", "sistema"]
    barra = Barra(imp)
    alto_testata = 38 if testata else 0
    if not testata:
        barra.testata.hide()
        barra.senza_fondo = True
    barra.resize(larghezza, max(200, altezza))
    barra.testata.setGeometry(0, 0, larghezza, 38)
    barra.scorri.setGeometry(0, alto_testata, larghezza, max(200, altezza) - alto_testata)
    if vere:
        campionatore = Campionatore(1.0, imp["riquadri"])
        letti = []
        campionatore.letto.connect(lambda stato: (letti.append(stato), barra.nuovi_dati(stato)))
        campionatore.start()
        attesa = time.monotonic()
        while len(letti) < 6 and time.monotonic() - attesa < 20:
            app.processEvents()
            time.sleep(0.05)
        campionatore.ferma()
        campionatore.wait(2500)
    else:
        barra.nuovi_dati(stato_finto(12))
    barra.anima(1.0)
    for riquadro in barra.riquadri:
        riquadro.a = dict(riquadro.t)
    barra.show()
    app.processEvents()
    if altezza <= 0:
        # altezza su misura: quanto serve ai riquadri, senza spazio vuoto in fondo
        serve = sum(r.altezza_voluta() for r in barra.riquadri) + 10 * max(0, len(barra.riquadri) - 1)
        nuova = serve + alto_testata + R.MARGINE
        barra.resize(larghezza, nuova)
        barra.scorri.setGeometry(0, alto_testata, larghezza, nuova - alto_testata)
        app.processEvents()
    time.sleep(0.4)
    app.processEvents()
    fondo = QPixmap(barra.size())
    fondo.fill(QColor("#1b2233") if testata else QColor(0, 0, 0, 0))
    p = QPainter(fondo)
    barra.render(p, QPoint(0, 0))
    p.end()
    fondo.save(percorso)
    print("foto:", percorso)
    return 0


class _FiloSemplice(QThread):
    """Una richiesta al sito fuori dal ciclo della finestra."""
    fatto = Signal(object, str)

    def __init__(self, cosa, parent=None):
        super().__init__(parent)
        self.cosa = cosa

    def run(self):
        try:
            self.fatto.emit(self.cosa(), "")
        except Exception as errore:
            self.fatto.emit(None, str(errore))


class UnaSola:
    """Una copia sola per utente: l'accesso a Windows e un doppio clic non devono farne nascere due.

    Due barre insieme si riservano lo spazio a vicenda e camminano verso il centro dello schermo.
    Se una copia c'è già, la nuova le dice di farsi vedere e se ne va.
    """

    def __init__(self, nome="tk-widget-barra"):
        from PySide6.QtNetwork import QLocalServer, QLocalSocket
        self.nome = nome
        self._QLocalServer = QLocalServer
        bussata = QLocalSocket()
        bussata.connectToServer(nome)
        self.libero = not bussata.waitForConnected(300)
        if not self.libero:
            bussata.write(b"mostrati")
            bussata.waitForBytesWritten(300)
            bussata.disconnectFromServer()
            self.servitore = None
            return
        QLocalServer.removeServer(nome)          # avanzo di una copia chiusa male
        self.servitore = QLocalServer()
        self.servitore.listen(nome)

    def quando_bussano(self, cosa_fare):
        if self.servitore:
            self.servitore.newConnection.connect(lambda: cosa_fare())


def _foto_impostazioni(percorso):
    """Fotografia della finestra delle impostazioni (prove della grafica)."""
    app = QApplication.instance() or QApplication(sys.argv)
    from PySide6.QtWidgets import QScrollArea
    finestra = FinestraImpostazioni(Impostazioni())
    finestra.show()
    app.processEvents()
    # per la fotografia si allunga la finestra quanto serve, così si vede tutto senza scorrere
    scorri = finestra.findChild(QScrollArea)
    dentro = scorri.widget()
    finestra.resize(540, 2400)
    app.processEvents()
    finestra.resize(540, dentro.height() + 170)
    app.processEvents()
    time.sleep(0.3)
    app.processEvents()
    lastra = QPixmap(finestra.size())
    lastra.fill(QColor("#eef1f7"))
    p = QPainter(lastra)
    finestra.render(p, QPoint(0, 0))
    p.end()
    lastra.save(percorso)
    print("foto:", percorso, finestra.size())
    return 0


def _collaudo(secondi=8.0):
    """Avvia tutto per qualche secondo con le letture vere, poi racconta cosa ha visto.
    Serve a controllare il programma dopo la costruzione del pacchetto."""
    import psutil
    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    programma = Programma(app)
    programma.imp.dati["riserva_spazio"] = False
    programma.barra.show()
    visti = []
    fatte = []
    programma.campionatore.letto.connect(lambda stato: visti.append(stato))

    def prova_azioni():
        """Le cose che si possono fare dalla barra: devono funzionare tutte senza inciampi."""
        programma.barra._cambia_lato()
        fatte.append("lato " + programma.imp["lato"])
        programma.imp["riquadri"] = [c for c in programma.imp["riquadri"] if c != "processi"]
        programma._riquadri_cambiati()
        fatte.append(f"riquadri {len(programma.barra.riquadri)}")
        programma.imp["nascondi_da_sola"] = True
        programma.barra.ritira(True)
        programma.barra.ritira(False)
        programma.imp["nascondi_da_sola"] = False
        fatte.append("ritiro")
        programma.apri_impostazioni()
        programma.finestra_imp.hide()
        fatte.append("impostazioni")
        programma.mostra_o_nascondi()
        programma.mostra_o_nascondi()
        fatte.append("nascondi e mostra")
        programma._stacco_dalle_impostazioni("orologio", True)
        fatte.append(f"staccati {len(programma.finestrelle)}")
        for chiave in list(programma.imp["riquadri"]):
            dove = programma.finestrelle.get(chiave)
            riquadro = dove.riquadro if dove else next(
                (r for r in programma.barra.riquadri if r.CHIAVE == chiave), None)
            if riquadro is not None:
                programma.apri_pannello(chiave, riquadro)
                app.processEvents()
        if programma.pannello is not None:
            programma.pannello.close()
        fatte.append("pannelli")
        programma.riattacca("orologio")
        fatte.append("rientro in barra")

    QTimer.singleShot(int(secondi * 600), prova_azioni)
    QTimer.singleShot(int(secondi * 1000), app.quit)
    partenza = time.monotonic()
    io = psutil.Process()
    cpu_prima = sum(io.cpu_times()[:2])
    app.exec()
    consumo = (sum(io.cpu_times()[:2]) - cpu_prima) / max(0.001, time.monotonic() - partenza) * 100
    programma.esci()
    if not visti:
        print("COLLAUDO FALLITO: nessuna lettura")
        return 1
    ultimo = visti[-1]
    print(f"letture: {len(visti)}")
    print(f"processore: {ultimo['cpu']['uso']:.1f}% su {ultimo['cpu']['logici']} thread "
          f"({ultimo['cpu']['nome']}), gradi: {ultimo['cpu']['gradi']}")
    print(f"memoria: {ultimo['memoria']['percento']:.1f}%  dischi: {len(ultimo['dischi'])}  "
          f"programmi visti: {ultimo['processi']['quanti']}")
    print(f"rete: giu {ultimo['rete']['giu']:.0f} B/s · su {ultimo['rete']['su']:.0f} B/s")
    print(f"riquadri disegnati: {len(programma.barra.riquadri)}")
    print(f"azioni provate: {', '.join(fatte) if fatte else 'nessuna'}")
    print(f"processore usato da tk-widget: {consumo:.1f}%")
    if len(fatte) < 5:
        print("COLLAUDO FALLITO: qualche azione non è arrivata in fondo")
        return 1
    print("COLLAUDO OK")
    return 0


def _prova_aggiornamento(argomenti):
    """--update-test <manifest> [--no-relaunch]: scarica e applica un aggiornamento senza finestre (build Mac e Linux)."""
    from tkwidget.util import is_installed, log_dir
    url = argomenti[argomenti.index("--update-test") + 1]
    registro = os.path.join(log_dir(), "update-test.log")

    def scrivi(testo):
        with open(registro, "a", encoding="utf-8") as fh:
            fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {testo}\n")

    try:
        m = updater.fetch_manifest(url)
        scrivi(f"manifest {m['version']} (installata {VERSION})")
        if not updater.is_newer(m["version"]):
            scrivi("nessun aggiornamento")
            return 0
        pacchetto = updater.asset_for(m)
        if pacchetto is None:
            scrivi(f"aggiornamento rifiutato: nessun file firmato valido per {updater.platform_key()}")
            return 2
        dest = os.path.join(updater.download_dir(), os.path.basename(pacchetto["url"].split("?")[0]))
        updater.download(pacchetto["url"], dest, pacchetto.get("sha256"))
        scrivi(f"scaricato e verificato: {dest}")
        if not is_installed():
            scrivi("versione di sviluppo: aggiornamento non applicato")
            return 3
        updater.apply_update(dest, relaunch="--no-relaunch" not in argomenti, new_version=m["version"])
        scrivi("installazione avviata")
        return 0
    except Exception as exc:
        scrivi(f"ERRORE: {exc}")
        return 1


def carattere(punti):
    """Carattere del programma; in cinese uno che ha gli ideogrammi semplificati (senza, Windows può
    scegliere un carattere giapponese)."""
    font = QFont()
    famiglie = ["Segoe UI"] if IS_WIN else []
    if LINGUA == "zh":
        famiglie += ["Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC"]
    if famiglie:
        font.setFamilies(famiglie)
    font.setPointSize(punti)
    return font


def _lingua_di_qt(app):
    """Finestre standard di Qt e date nella lingua del programma: l'inglese è già il loro."""
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
    QLocale.setDefault(QLocale(QT[LINGUA]))
    if LINGUA == "en":
        return
    traduttore = QTranslator(app)
    nome = "qtbase_" + {"zh": "zh_CN"}.get(LINGUA, LINGUA)
    if traduttore.load(nome, QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)) \
            or traduttore.load(nome, os.path.dirname(asset(nome + ".qm"))):   # programma compilato per lo Store
        app.installTranslator(traduttore)
        app._traduttore = traduttore


def main(argomenti=None):
    argomenti = list(sys.argv[1:] if argomenti is None else argomenti)
    if "--esito" in argomenti:
        # collaudi del programma compilato, che non ha una console: quello che racconta va in un file
        i = argomenti.index("--esito")
        sys.stdout = sys.stderr = open(argomenti[i + 1], "w", encoding="utf-8", buffering=1)
        del argomenti[i:i + 2]
    if "--update-test" in argomenti:
        return _prova_aggiornamento(argomenti)
    if "--installa" in argomenti and not da_store():   # nello Store installa Windows
        from tkwidget.installazione import FinestraInstalla
        app = QApplication(sys.argv)
        app.setWindowIcon(icona_del_programma())
        finestra = FinestraInstalla()
        finestra.show()
        return app.exec()
    if "--foto-impostazioni" in argomenti:
        i = argomenti.index("--foto-impostazioni")
        return _foto_impostazioni(argomenti[i + 1] if len(argomenti) > i + 1 else "impostazioni.png")
    if "--collaudo" in argomenti:
        i = argomenti.index("--collaudo")
        return _collaudo(float(argomenti[i + 1]) if len(argomenti) > i + 1 else 8.0)
    if "--foto" in argomenti:
        i = argomenti.index("--foto")
        percorso = argomenti[i + 1] if len(argomenti) > i + 1 else "tk-widget.png"
        larghezza = int(argomenti[i + 2]) if len(argomenti) > i + 2 else 320
        altezza = int(argomenti[i + 3]) if len(argomenti) > i + 3 else 1000
        return _foto(percorso, larghezza, vere="--vere" in argomenti, altezza=altezza,
                     testata="--senza-testata" not in argomenti)

    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontCreateNativeWidgetSiblings, True)
    app = QApplication(sys.argv)
    _lingua_di_qt(app)
    if IS_WIN and not da_store():   # nel pacchetto dello Store l'identità la dà Windows
        # senza questo Windows mostra l'icona di Python nella barra delle applicazioni
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("TecnikGeek.tk-widget")
        except Exception:
            pass
    app.setApplicationName(APP_TITLE)
    app.setApplicationVersion(VERSION)   # niente setApplicationDisplayName: raddoppia il titolo
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(icona_del_programma())
    app.setFont(carattere(10))

    unica = UnaSola()
    if not unica.libero:
        print("tk-widget è già in funzione: gli ho detto di farsi vedere.")
        return 0

    try:
        installa_voce_menu()        # «tk-widget» nel menu Start / nel menu delle applicazioni
    except Exception:
        pass

    programma = Programma(app)
    unica.quando_bussano(programma.fatti_vedere)
    programma.crea_finestrelle()
    for finestrella in programma.finestrelle.values():
        finestrella.show()
    programma.barra.show()
    programma.sistema_barra()
    if "--prova-store" in argomenti:
        from tkwidget.prova_store import run as prova_store
        i = argomenti.index("--prova-store")
        return prova_store(app, programma, argomenti[i + 1], argomenti[i + 2])
    # Microsoft Store: l'attività di avvio di Windows lancia il programma senza argomenti
    if "--in-sottofondo" in argomenti or da_store():
        # all'accensione il desktop di Windows non è ancora a posto: ci si risistema poco dopo
        QTimer.singleShot(6000, programma._risistema_adesso)
        QTimer.singleShot(20000, programma._risistema_adesso)
    if da_store():
        def _icona_primo_avvio():
            try:
                from tkwidget import tk_icona_store
                tk_icona_store.primo_avvio("tk-widget", "tk-widget - barra con orologio, memoria e processore")
            except Exception:
                pass
        QTimer.singleShot(3000, _icona_primo_avvio)
    if "--impostazioni" in argomenti:
        programma.apri_impostazioni()
    return app.exec()
