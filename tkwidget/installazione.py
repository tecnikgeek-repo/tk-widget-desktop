"""Installazione di tk-widget senza installer .exe.

Il «Controllo intelligente delle app» di Windows 11 blocca gli eseguibili nuovi e non firmati: un
setup.exe nostro verrebbe fermato prima ancora di partire. Qui l'installazione la fa il programma
stesso, che gira con il pythonw.exe di Python (firmato e conosciuto): copia la cartella in
%LOCALAPPDATA%\\Programs\\tk-widget, crea i collegamenti, la voce in «Installazione applicazioni» e
il file di disinstallazione.
"""
import os
import shutil
import subprocess
import sys

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from tkwidget import APP_TITLE, AUTHOR, AUTHOR_URL, VERSION
from tkwidget.util import APP_ROOT, IS_WIN, asset

CHIAVE_DISINSTALLA = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\tk-widget"

SCRIPT_DISINSTALLA = """@echo off
rem Toglie tk-widget: chiude il programma, cancella collegamenti e cartella. Solo comandi di Windows.
setlocal
set "BASE=%~dp0"
taskkill /f /im pythonw.exe /fi "WINDOWTITLE eq tk-widget*" >nul 2>&1
wmic process where "name='pythonw.exe' and commandline like '%%tk-widget%%'" call terminate >nul 2>&1
ping 127.0.0.1 -n 3 >nul
del /q "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\tk-widget.lnk" >nul 2>&1
del /q "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup\\tk-widget.lnk" >nul 2>&1
reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\tk-widget" /f >nul 2>&1
rmdir /s /q "%BASE%app" >nul 2>&1
echo tk-widget e' stato tolto. Le impostazioni restano nella cartella Dati.
copy /y "%~f0" "%TEMP%\\tk-widget-fine.cmd" >nul 2>&1
start "" /min cmd /c ""%TEMP%\\tk-widget-fine.cmd" --pulisci "%BASE%""
exit /b 0
"""


def cartella_predefinita():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Programs", APP_TITLE)


def gia_installato():
    destinazione = cartella_predefinita()
    return os.path.isfile(os.path.join(destinazione, "app", "run.py"))


def installa(destinazione=None, avvia_con_windows=True, avanzamento=None):
    """Copia il programma, crea i collegamenti e la voce di disinstallazione. Torna la cartella."""
    if not IS_WIN:
        raise RuntimeError("questa installazione è per Windows")
    destinazione = destinazione or cartella_predefinita()
    sorgente = APP_ROOT
    arrivo = os.path.join(destinazione, "app")
    if os.path.normcase(sorgente) == os.path.normcase(arrivo):
        raise RuntimeError("tk-widget è già installato in questa cartella")

    def dillo(testo, quanto):
        if avanzamento:
            avanzamento(testo, quanto)

    dillo("Copio i file…", 10)
    if os.path.isdir(arrivo):
        vecchia = arrivo + ".vecchia"
        shutil.rmtree(vecchia, ignore_errors=True)
        os.rename(arrivo, vecchia)
    else:
        vecchia = None
    try:
        shutil.copytree(sorgente, arrivo, ignore=shutil.ignore_patterns("Dati", "__pycache__", "*.log"))
    except Exception:
        if vecchia and not os.path.isdir(arrivo):
            os.rename(vecchia, arrivo)
        raise
    if vecchia:
        shutil.rmtree(vecchia, ignore_errors=True)
    os.makedirs(os.path.join(destinazione, "Dati"), exist_ok=True)

    dillo("Creo i collegamenti…", 65)
    from tkwidget import collegamenti
    pythonw = os.path.join(arrivo, "python", "pythonw.exe")
    avvio = os.path.join(arrivo, "run.py")
    icona = os.path.join(arrivo, "assets", "tk-widget.ico")
    menu = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs",
                        f"{APP_TITLE}.lnk")
    collegamenti.scrivi(menu, pythonw, f'"{avvio}"', arrivo, "I riquadri del tuo computer", icona)
    partenza = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu",
                            "Programs", "Startup", f"{APP_TITLE}.lnk")
    if avvia_con_windows:
        collegamenti.scrivi(partenza, pythonw, f'"{avvio}" --in-sottofondo', arrivo,
                            "I riquadri del tuo computer", icona)
    elif os.path.isfile(partenza):
        os.remove(partenza)

    dillo("Registro il programma…", 85)
    disinstalla_cmd = os.path.join(destinazione, f"Disinstalla {APP_TITLE}.cmd")
    with open(disinstalla_cmd, "w", encoding="ascii", errors="replace", newline="\r\n") as fh:
        fh.write(SCRIPT_DISINSTALLA)
    _scrivi_registro(destinazione, disinstalla_cmd, icona)
    dillo("Fatto.", 100)
    return destinazione


def _scrivi_registro(destinazione, disinstalla_cmd, icona):
    """Voce in «Installazione applicazioni» (solo per l'utente, niente permessi di amministratore)."""
    import winreg
    peso = sum(os.path.getsize(os.path.join(radice, f))
               for radice, _, file in os.walk(destinazione) for f in file) // 1024
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CHIAVE_DISINSTALLA) as chiave:
        valori = {
            "DisplayName": APP_TITLE,
            "DisplayVersion": VERSION,
            "Publisher": AUTHOR,
            "URLInfoAbout": AUTHOR_URL,
            "DisplayIcon": icona,
            "InstallLocation": destinazione,
            "UninstallString": f'cmd.exe /c ""{disinstalla_cmd}""',
            "NoModify": 1,
            "NoRepair": 1,
            "EstimatedSize": peso,
        }
        for nome, valore in valori.items():
            tipo = winreg.REG_DWORD if isinstance(valore, int) else winreg.REG_SZ
            winreg.SetValueEx(chiave, nome, 0, tipo, valore)


def avvia_installato(destinazione):
    pythonw = os.path.join(destinazione, "app", "python", "pythonw.exe")
    avvio = os.path.join(destinazione, "app", "run.py")
    subprocess.Popen([pythonw, avvio], cwd=os.path.join(destinazione, "app"), creationflags=0x08000000)


# ------------------------------------------------------------------ passaggio al Microsoft Store
def _cartella_di_questa_copia():
    """La cartella che contiene app\\ (e Dati\\) della copia in esecuzione."""
    return os.path.dirname(APP_ROOT)


def installata():
    """True se questa copia è quella installata (voce in «App installate» che punta qui), False per la copia
    portatile, anche quando sullo stesso computer c'è pure una copia installata."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHIAVE_DISINSTALLA) as chiave:
            dove = winreg.QueryValueEx(chiave, "InstallLocation")[0]
    except OSError:
        return False
    return bool(dove) and os.path.normcase(os.path.abspath(dove)) == \
        os.path.normcase(os.path.abspath(_cartella_di_questa_copia()))


def togli_in_silenzio():
    """Passaggio al Microsoft Store (tk_passa_store): toglie questa copia senza domande né avvisi.

    Via programma (app\\), collegamenti (menu Start, desktop, avvio con Windows), voce in «App installate» e
    «Disinstalla tk-widget.cmd». La cartella «Dati» con le impostazioni resta: la versione dello Store la riprende
    da lì (e chi torna alla versione del sito ritrova tutto)."""
    if not installata():
        return
    radice = _cartella_di_questa_copia()
    app = os.path.join(radice, "app")
    if not os.path.isfile(os.path.join(app, "python", "pythonw.exe")):
        return
    programmi = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs")
    scrivania = os.path.join(os.environ.get("USERPROFILE", os.path.expanduser("~")), "Desktop")
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf)   # desktop vero (anche se spostato)
        scrivania = buf.value or scrivania
    except Exception:
        pass
    for lnk in (os.path.join(programmi, f"{APP_TITLE}.lnk"),
                os.path.join(programmi, "Startup", f"{APP_TITLE}.lnk"),
                os.path.join(scrivania, f"{APP_TITLE}.lnk"),
                os.path.join(radice, f"{APP_TITLE}.lnk")):
        try:
            os.remove(lnk)
        except OSError:
            pass
    # i file del programma si tolgono dopo la chiusura di questo processo, che li sta usando; la voce in «App
    # installate» si toglie insieme a loro: la versione dello Store, appena aperta, ci legge dove sono i Dati.
    # «Dati» si toglie solo se è vuota (rd senza /s), e con lei la cartella del programma
    q = lambda p: f'"{p}"'
    voce = "HKCU\\" + CHIAVE_DISINSTALLA
    passi = [f"ping 127.0.0.1 -n 9",
             f"reg delete {q(voce)} /f",
             f"rmdir /s /q {q(app)}",
             f"rmdir /s /q {q(app + '.vecchia')}",
             f"rmdir /s /q {q(app + '.nuova')}",
             f"del /f /q {q(os.path.join(radice, f'Disinstalla {APP_TITLE}.cmd'))}",
             f"rd {q(os.path.join(radice, 'Dati'))}",
             f"rd {q(radice)}"]
    # ogni passo con le sue uscite buttate via: il processo è staccato (senza console) e al primo messaggio
    # d'errore (es. una cartella che non c'è) cmd si fermerebbe lasciando lì il resto
    cmd = " & ".join(f"{passo} >nul 2>&1" for passo in passi)
    # riga di comando intera (non una lista): da una lista Python passerebbe le virgolette come \\" e cmd non
    # riconoscerebbe i percorsi; con /s cmd toglie solo le virgolette esterne
    subprocess.Popen(f'cmd.exe /d /s /c "{cmd}"', cwd=os.environ.get("TEMP", "C:\\"),
                     creationflags=0x08000000 | 0x00000008, close_fds=True)


# ------------------------------------------------------------------ finestra
STILE = """
QWidget#radice { background:#eef1f7; font-family:"Segoe UI","Inter",sans-serif; color:#0f172a; }
QFrame#testata { background:#0f172a; }
QLabel#marchio { color:#fff; font-size:19px; font-weight:800; }
QLabel#sotto { color:#cbd5e1; font-size:11px; }
QFrame#card { background:#fff; border-radius:14px; }
QLabel#campo { font-size:13px; font-weight:600; }
QLabel#nota { color:#64748b; font-size:11px; }
QPushButton { background:#fff; border:1px solid #cbd5e1; border-radius:9px; padding:0 16px;
              min-height:36px; font-weight:600; }
QPushButton:hover { background:#f1f5f9; }
QPushButton#accento { background:#7c3aed;
                      border:0; color:#fff; font-weight:800; }
QPushButton#accento:disabled { background:#cbd5e1; }
QProgressBar { background:#e2e8f0; border:0; border-radius:4px; max-height:8px; }
QProgressBar::chunk { background:#8b5cf6;
                      border-radius:4px; }
"""


class _Lavoro(QThread):
    passo = Signal(str, int)
    finito = Signal(str, str)

    def __init__(self, avvia_con_windows, parent=None):
        super().__init__(parent)
        self.avvia_con_windows = avvia_con_windows

    def run(self):
        try:
            dove = installa(avvia_con_windows=self.avvia_con_windows,
                            avanzamento=lambda t, q: self.passo.emit(t, q))
            self.finito.emit(dove, "")
        except Exception as errore:
            self.finito.emit("", str(errore))


class FinestraInstalla(QWidget):
    """Finestra di installazione: una schermata, un pulsante."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("radice")
        self.setStyleSheet(STILE)
        self.setWindowTitle(f"Installazione di {APP_TITLE}")
        self.setFixedSize(520, 330)
        self.dove = None

        fuori = QVBoxLayout(self)
        fuori.setContentsMargins(0, 0, 0, 0)
        fuori.setSpacing(0)

        testata = QFrame()
        testata.setObjectName("testata")
        testata.setFixedHeight(76)
        riga = QHBoxLayout(testata)
        riga.setContentsMargins(22, 0, 22, 0)
        riga.setSpacing(14)
        from tkwidget.impostazioni import Logo
        riga.addWidget(Logo())
        testo = QVBoxLayout()
        testo.setSpacing(2)
        nome = QLabel(APP_TITLE)
        nome.setObjectName("marchio")
        sotto = QLabel(f"versione {VERSION} · i riquadri del tuo computer")
        sotto.setObjectName("sotto")
        testo.addWidget(nome)
        testo.addWidget(sotto)
        riga.addLayout(testo, 1)
        fuori.addWidget(testata)

        corpo = QVBoxLayout()
        corpo.setContentsMargins(22, 20, 22, 20)
        corpo.setSpacing(12)
        self.spiega = QLabel("tk-widget verrà installato per te soltanto, senza chiedere i permessi "
                             "di amministratore, in:")
        self.spiega.setObjectName("campo")
        self.spiega.setWordWrap(True)
        corpo.addWidget(self.spiega)
        self.percorso = QLabel(cartella_predefinita())
        self.percorso.setObjectName("nota")
        self.percorso.setWordWrap(True)
        corpo.addWidget(self.percorso)

        self.avanzamento = QProgressBar()
        self.avanzamento.setTextVisible(False)
        self.avanzamento.hide()
        corpo.addWidget(self.avanzamento)
        self.stato = QLabel("Si aggiunge al menu Start e parte da solo a ogni accensione "
                            "(si può cambiare nelle impostazioni).")
        self.stato.setObjectName("nota")
        self.stato.setWordWrap(True)
        corpo.addWidget(self.stato)
        corpo.addStretch(1)

        pulsanti = QHBoxLayout()
        pulsanti.setSpacing(10)
        pulsanti.addStretch(1)
        self.chiudi = QPushButton("Annulla")
        self.chiudi.clicked.connect(self.close)
        pulsanti.addWidget(self.chiudi)
        self.vai = QPushButton("Installa adesso")
        self.vai.setObjectName("accento")
        self.vai.clicked.connect(self._installa)
        pulsanti.addWidget(self.vai)
        corpo.addLayout(pulsanti)
        fuori.addLayout(corpo)

    def _installa(self):
        self.vai.setEnabled(False)
        self.avanzamento.show()
        self._lavoro = _Lavoro(True, self)
        self._lavoro.passo.connect(self._passo)
        self._lavoro.finito.connect(self._fine)
        self._lavoro.start()

    def _passo(self, testo, quanto):
        self.stato.setText(testo)
        self.avanzamento.setValue(quanto)

    def _fine(self, dove, errore):
        self.avanzamento.hide()
        if errore:
            self.vai.setEnabled(True)
            self.stato.setText("Non è riuscita: " + errore)
            self.stato.setStyleSheet("color:#dc2626;")
            return
        self.dove = dove
        self.spiega.setText("tk-widget è installato.")
        self.stato.setText("Lo trovi nel menu Start e parte da solo a ogni accensione. "
                           "Per toglierlo: Installazione applicazioni di Windows.")
        self.stato.setStyleSheet("color:#16a34a;")
        self.vai.setText("Avvia tk-widget")
        self.vai.setEnabled(True)
        self.vai.clicked.disconnect()
        self.vai.clicked.connect(self._avvia)
        self.chiudi.setText("Chiudi")

    def _avvia(self):
        avvia_installato(self.dove)
        self.close()
