"""Percorsi, impostazioni e piccole utilità di sistema (Windows, Mac e Linux)."""
import json
import os
import sys

from tkwidget import APP_TITLE

APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform == "win32"
IS_LINUX = sys.platform.startswith("linux")
LINUX_DESKTOP_ID = "tk-widget"


def mac_bundle_path():
    """Percorso di «tk-widget.app» se il programma gira dal bundle macOS."""
    exe = os.path.abspath(sys.executable)
    marker = ".app/Contents/MacOS/"
    i = exe.find(marker)
    return exe[:i + 4] if i >= 0 else None


def appimage_path():
    """Linux: il file AppImage da cui gira il programma (vuoto se gira dai sorgenti)."""
    return os.environ.get("APPIMAGE", "")


def is_installed():
    """True se gira dal pacchetto (Windows: Python incluso accanto; Mac: bundle; Linux: AppImage)."""
    if IS_MAC:
        return bool(getattr(sys, "frozen", False) and mac_bundle_path())
    if IS_LINUX:
        return bool(appimage_path())
    bundled = os.path.join(APP_ROOT, "python")
    return os.path.isfile(os.path.join(bundled, "pythonw.exe")) and \
        os.path.normcase(os.path.abspath(sys.base_prefix)) == os.path.normcase(bundled)


def _writable_dir(path):
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".prova")
        open(probe, "w").close()
        os.remove(probe)
        return True
    except OSError:
        return False


def da_store():
    from tkwidget.store import da_store as _da_store
    return _da_store()


def _cartelle_della_versione_del_sito():
    """Dove può avere le impostazioni chi usava tk-widget scaricato dal sito: la cartella «Dati»
    dell'installazione (letta dalla voce di «Installazione applicazioni») o quella predefinita."""
    cartelle = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Uninstall\tk-widget") as chiave:
            cartelle.append(os.path.join(winreg.QueryValueEx(chiave, "InstallLocation")[0], "Dati"))
    except OSError:
        pass
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    cartelle.append(os.path.join(base, "Programs", APP_TITLE, "Dati"))
    cartelle.append(os.path.join(os.path.expanduser("~"), "Documents", APP_TITLE))
    return cartelle


def _porta_dati_dal_sito(arrivo):
    """Versione dello Store, primo avvio: le impostazioni della versione del sito vengono con l'utente.
    Si copia il file una volta sola; da qui in poi le due versioni non si pestano i piedi."""
    import shutil
    destinazione = os.path.join(arrivo, "impostazioni.json")
    if os.path.isfile(destinazione):
        return
    for cartella in _cartelle_della_versione_del_sito():
        sorgente = os.path.join(cartella, "impostazioni.json")
        if os.path.normcase(os.path.abspath(cartella)) != os.path.normcase(os.path.abspath(arrivo)) \
                and os.path.isfile(sorgente):
            try:
                shutil.copyfile(sorgente, destinazione)
                return
            except OSError:
                continue


_DATI = None


def data_dir():
    """Cartella delle impostazioni. Windows: «Dati» accanto al programma; Microsoft Store: %LOCALAPPDATA%\\tk-widget
    (Windows la tiene nella cartella privata del pacchetto). Mac: Application Support.
    Linux: ~/.local/share/tk-widget. TKWIDGET_DATA la sostituisce (prove)."""
    global _DATI
    if _DATI and os.path.isdir(_DATI):
        return _DATI
    if os.environ.get("TKWIDGET_DATA"):
        path = os.environ["TKWIDGET_DATA"]
    elif IS_WIN and da_store():
        # la cartella del programma (WindowsApps) è di sola lettura
        path = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), APP_TITLE)
        if _writable_dir(path):
            _porta_dati_dal_sito(path)
    elif IS_MAC:
        path = os.path.join(os.path.expanduser("~"), "Library", "Application Support", APP_TITLE)
    elif IS_LINUX:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
        path = os.path.join(base, APP_TITLE)
    elif is_installed():
        path = os.path.join(os.path.dirname(APP_ROOT), "Dati")
    else:
        # dai sorgenti: fuori dalla cartella del progetto (che su questo computer sta in Dropbox)
        path = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), APP_TITLE)
    if not _writable_dir(path):
        path = os.path.join(os.path.expanduser("~"), "Documents", APP_TITLE)
        os.makedirs(path, exist_ok=True)
    _DATI = path
    return path


def log_dir():
    """I registri stanno insieme alle impostazioni."""
    return data_dir()


def asset(nome):
    """File dentro «assets», anche quando il programma gira impacchettato."""
    return os.path.join(getattr(sys, "_MEIPASS", APP_ROOT), "assets", nome)


# ---------------------------------------------------------------- numeri nella lingua del programma
def misura(n, decimali=1):
    """Byte in B/KB/MB/GB/TB con i separatori e le unità della lingua (1,5 GB · 1.5 GB · 1,5 Go)."""
    from tkwidget.lingua import UNITA, numero as _numero
    n = float(n or 0)
    for i, unita in enumerate(UNITA):
        if n < 1024 or i == len(UNITA) - 1:
            if i == 0:
                return f"{n:.0f} {unita}"
            return _numero(n, decimali) + " " + unita
        n /= 1024


def velocita(byte_al_secondo):
    """Velocità di rete leggibile (KB/s, MB/s)."""
    from tkwidget.lingua import AL_SECONDO
    return misura(byte_al_secondo, 1) + AL_SECONDO


def numero(valore, decimali=0):
    from tkwidget.lingua import numero as _numero
    return _numero(valore, decimali)


def durata(secondi):
    """Tempo di accensione: «3 g 4 h», «5 h 12 m», «42 m»."""
    from tkwidget.lingua import T
    secondi = int(max(0, secondi))
    giorni, resto = divmod(secondi, 86400)
    ore, resto = divmod(resto, 3600)
    minuti = resto // 60
    if giorni:
        return T("{0} g {1} h", giorni, ore)
    if ore:
        return T("{0} h {1} m", ore, minuti)
    return T("{0} m", minuti)


# ---------------------------------------------------------------- impostazioni
PREDEFINITE = {
    "lato": "destra",              # destra | sinistra
    "schermo": 0,                  # indice dello schermo
    "larghezza": 300,
    "opacita": 92,                 # 40-100
    "sopra_le_finestre": False,
    "riserva_spazio": True,        # le finestre massimizzate non ci finiscono sotto (Windows)
    "nascondi_da_sola": False,     # si ritira sul bordo e torna avvicinando il mouse
    "animazioni": True,
    "intervallo": 1.0,             # secondi tra una lettura e l'altra
    "avvio_automatico": False,
    "margine_alto": 0,
    "riquadri": ["orologio", "cpu", "memoria", "dischi", "rete", "processi", "sistema"],
    "liberi": {},                  # riquadri staccati sul desktop: chiave -> {x, y, larghezza}
    "gpu_vista": False,            # acceso da solo se il computer ha una GPU leggibile
    "controlla_aggiornamenti": True,
    "statistiche": False,          # invio anonimo, solo se l'utente dice di sì
    "ultimo_controllo": 0,
}


class Impostazioni:
    """Impostazioni in un file JSON nella cartella dei dati."""

    def __init__(self):
        self.percorso = os.path.join(data_dir(), "impostazioni.json")
        self.dati = dict(PREDEFINITE)
        try:
            with open(self.percorso, "r", encoding="utf-8") as fh:
                salvate = json.load(fh)
            if isinstance(salvate, dict):
                self.dati.update(salvate)
        except Exception:
            pass

    def __getitem__(self, chiave):
        return self.dati.get(chiave, PREDEFINITE.get(chiave))

    def get(self, chiave, riserva=None):
        return self.dati.get(chiave, PREDEFINITE.get(chiave, riserva))

    def __setitem__(self, chiave, valore):
        self.dati[chiave] = valore
        self.salva()

    def aggiorna(self, **valori):
        self.dati.update(valori)
        self.salva()

    def salva(self):
        try:
            with open(self.percorso, "w", encoding="utf-8") as fh:
                json.dump(self.dati, fh, ensure_ascii=False, indent=1)
        except OSError:
            pass


# ---------------------------------------------------------------- avvio con il computer
def _comando_avvio():
    """Riga di comando per riavviare questo stesso programma."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--in-sottofondo"]
    pyw = sys.executable
    if IS_WIN and os.path.basename(pyw).lower() == "python.exe":
        candidato = os.path.join(os.path.dirname(pyw), "pythonw.exe")
        if os.path.isfile(candidato):
            pyw = candidato
    return [pyw, os.path.join(APP_ROOT, "run.py"), "--in-sottofondo"]


def avvio_automatico(acceso=None):
    """Avvio insieme al computer. Senza argomento dice soltanto se è attivo.
    Microsoft Store: lo decide l'attività di avvio del pacchetto (vedi avvio_store), niente collegamenti."""
    if IS_WIN and da_store():
        from tkwidget import avvio_store
        if acceso is None:
            return avvio_store.acceso()
        stato = avvio_store.accendi() if acceso else avvio_store.spegni()
        return avvio_store.acceso(stato)
    if IS_WIN:
        cartella = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows",
                                "Start Menu", "Programs", "Startup")
        lnk = os.path.join(cartella, f"{APP_TITLE}.lnk")
        if acceso is None:
            return os.path.isfile(lnk)
        if acceso:
            _collegamento_windows(cartella, lnk)
        elif os.path.isfile(lnk):
            os.remove(lnk)
        return acceso
    if IS_MAC:
        plist = os.path.join(os.path.expanduser("~"), "Library", "LaunchAgents", "com.tecnikgeek.tkwidget.plist")
        if acceso is None:
            return os.path.isfile(plist)
        if acceso:
            comando = _comando_avvio()
            righe = "".join(f"<string>{pezzo}</string>" for pezzo in comando)
            os.makedirs(os.path.dirname(plist), exist_ok=True)
            with open(plist, "w", encoding="utf-8") as fh:
                fh.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                         '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                         '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                         '<plist version="1.0"><dict>\n'
                         '<key>Label</key><string>com.tecnikgeek.tkwidget</string>\n'
                         f'<key>ProgramArguments</key><array>{righe}</array>\n'
                         '<key>RunAtLoad</key><true/>\n</dict></plist>\n')
        elif os.path.isfile(plist):
            os.remove(plist)
        return acceso
    # Linux
    cartella = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config"),
                            "autostart")
    desktop = os.path.join(cartella, f"{LINUX_DESKTOP_ID}.desktop")
    if acceso is None:
        return os.path.isfile(desktop)
    if acceso:
        comando = appimage_path() or " ".join(_comando_avvio())
        os.makedirs(cartella, exist_ok=True)
        with open(desktop, "w", encoding="utf-8") as fh:
            fh.write("[Desktop Entry]\nType=Application\nName=tk-widget\n"
                     f"Exec={comando} --in-sottofondo\nX-GNOME-Autostart-enabled=true\nTerminal=false\n")
    elif os.path.isfile(desktop):
        os.remove(desktop)
    return acceso


def _collegamento_windows(cartella, lnk):
    """Collegamento nella cartella Esecuzione automatica (senza librerie esterne)."""
    comando = _comando_avvio()
    argomenti = " ".join(f'"{pezzo}"' if " " in pezzo else pezzo for pezzo in comando[1:])
    icona = asset("tk-widget.ico")
    os.makedirs(cartella, exist_ok=True)
    _scrivi_collegamento(lnk, comando[0], argomenti, icona if os.path.isfile(icona) else "")


def installa_voce_menu():
    """Mette «tk-widget» nel menu Start (Windows) o nel menu delle applicazioni (Linux), con la sua
    icona. Si rifà a ogni avvio se il percorso è cambiato: così la voce resta giusta anche dopo un
    aggiornamento o uno spostamento della cartella."""
    from tkwidget.lingua import T
    if IS_MAC:
        return False          # sul Mac il programma sta già in Applicazioni
    if IS_WIN and da_store():
        return False          # Microsoft Store: la voce del menu Start la mette Windows
    if IS_WIN:
        cartella = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows",
                                "Start Menu", "Programs")
        lnk = os.path.join(cartella, f"{APP_TITLE}.lnk")
        comando = _comando_avvio()
        bersaglio = comando[0]
        argomenti = " ".join(f'"{pezzo}"' for pezzo in comando[1:] if pezzo != "--in-sottofondo")
        icona = asset("tk-widget.ico")
        if not os.path.isfile(icona):
            icona = bersaglio
        if os.path.isfile(lnk) and _collegamento_gia_giusto(lnk, bersaglio, argomenti):
            return False
        _scrivi_collegamento(lnk, bersaglio, argomenti, icona)
        return True
    # Linux: file .desktop nel menu delle applicazioni
    cartella = os.path.join(os.environ.get("XDG_DATA_HOME") or
                            os.path.join(os.path.expanduser("~"), ".local", "share"), "applications")
    desktop = os.path.join(cartella, f"{LINUX_DESKTOP_ID}.desktop")
    comando = appimage_path() or " ".join(_comando_avvio()[:2])
    testo = "\n".join(["[Desktop Entry]", "Type=Application", "Name=tk-widget",
                       "Comment=" + T("I riquadri del tuo computer sul lato dello schermo"),
                       "Exec=" + comando, "Icon=" + asset("tk-widget-256.png"),
                       "Categories=Utility;System;Monitor;", "Terminal=false", ""])
    try:
        os.makedirs(cartella, exist_ok=True)
        if os.path.isfile(desktop) and open(desktop, encoding="utf-8").read() == testo:
            return False
        with open(desktop, "w", encoding="utf-8") as fh:
            fh.write(testo)
        return True
    except OSError:
        return False


def _collegamento_gia_giusto(lnk, bersaglio, argomenti):
    from tkwidget import collegamenti
    try:
        letto = collegamenti.leggi(lnk)
    except Exception:
        return False
    return bool(letto) and letto[0].lower() == bersaglio.lower() and letto[1] == argomenti


def _scrivi_collegamento(lnk, bersaglio, argomenti, icona=""):
    """Niente PowerShell: con il Controllo intelligente delle app non potrebbe creare collegamenti."""
    from tkwidget import collegamenti
    from tkwidget.lingua import T
    collegamenti.scrivi(lnk, bersaglio, argomenti, APP_ROOT, T("I riquadri del tuo computer"), icona)


def riavvia():
    """Riavvia il programma (dopo un cambio che richiede di ricreare la finestra)."""
    import subprocess
    comando = _comando_avvio()
    kwargs = {"creationflags": 0x08000000} if IS_WIN else {}
    subprocess.Popen([pezzo for pezzo in comando if pezzo != "--in-sottofondo"], cwd=APP_ROOT, **kwargs)
