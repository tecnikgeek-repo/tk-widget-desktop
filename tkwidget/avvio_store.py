"""Avvio con Windows nella versione del Microsoft Store.

Nel pacchetto MSIX il programma non può scrivere nella cartella Esecuzione automatica né nella chiave Run del
registro: l'avvio lo dichiara il manifest (desktop:StartupTask «TkWidgetAvvio», spento finché l'utente non lo
accende) e lo si accende o spegne con l'API di Windows StartupTask. Nessuna libreria in più: le poche chiamate
WinRT che servono si fanno con ctypes, in un filo a parte (apartment multithread), così la finestra non si
ferma e non conta l'apartment di Qt.

L'utente lo può spegnere anche da Impostazioni di Windows > App > Avvio: allora il programma non lo riaccende
da solo (Windows non lo permette) e gli indica dove farlo.
"""
import ctypes
import threading
import time
import uuid
from ctypes import POINTER, byref, c_int, c_uint32, c_void_p

ID_ATTIVITA = "TkWidgetAvvio"          # TaskId nel manifest (pacchetti/store/AppxManifest.xml)
IMPOSTAZIONI_WINDOWS = "ms-settings:startupapps"

# StartupTaskState
SPENTO, SPENTO_DALL_UTENTE, ACCESO, SPENTO_DAI_CRITERI, ACCESO_DAI_CRITERI = 0, 1, 2, 3, 4

_IID_STATICHE = "ee5b60bd-a148-41a7-b26e-e8b88a1e62f8"     # IStartupTaskStatics
_IID_INFO_ASINCRONA = "00000036-0000-0000-c000-000000000046"   # IAsyncInfo


def _guid(testo):
    return (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(testo).bytes_le)


def _metodo(oggetto, indice, *tipi):
    """Funzione numero `indice` della tabella virtuale di un oggetto COM/WinRT."""
    tabella = ctypes.cast(oggetto, POINTER(POINTER(c_void_p)))[0]
    return ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *tipi)(tabella[indice])


def _rilascia(oggetto):
    if oggetto:
        _metodo(oggetto, 2)(oggetto)


class _WinRT:
    def __init__(self):
        self.combase = ctypes.WinDLL("combase")
        self.combase.WindowsCreateString.argtypes = [ctypes.c_wchar_p, c_uint32, POINTER(c_void_p)]
        self.combase.WindowsDeleteString.argtypes = [c_void_p]
        self.combase.RoGetActivationFactory.argtypes = [c_void_p, c_void_p, POINTER(c_void_p)]
        self.combase.RoGetActivationFactory.restype = ctypes.HRESULT
        self.combase.RoInitialize.argtypes = [c_int]
        self.combase.RoInitialize.restype = ctypes.HRESULT
        self.combase.RoInitialize(1)       # RO_INIT_MULTITHREADED: filo nuovo, apartment suo

    def stringa(self, testo):
        h = c_void_p()
        self.combase.WindowsCreateString(testo, len(testo), byref(h))
        return h

    def attendi(self, operazione, secondi=10.0):
        """Aspetta la fine di un'operazione asincrona di WinRT e ne prende il risultato."""
        info = c_void_p()
        _metodo(operazione, 0, c_void_p, POINTER(c_void_p))(operazione, _guid(_IID_INFO_ASINCRONA), byref(info))
        try:
            fine = time.monotonic() + secondi
            stato = c_int(0)
            while True:
                _metodo(info, 7, POINTER(c_int))(info, byref(stato))        # get_Status
                if stato.value != 0 or time.monotonic() > fine:
                    break
                time.sleep(0.02)
            if stato.value != 1:                                             # 1 = Completed
                codice = c_int(0)
                _metodo(info, 8, POINTER(c_int))(info, byref(codice))      # get_ErrorCode
                raise OSError(f"StartupTask: operazione non riuscita (stato {stato.value}, {codice.value & 0xFFFFFFFF:#x})")
        finally:
            _rilascia(info)

    def attivita(self):
        """L'oggetto StartupTask del manifest."""
        nome = self.stringa("Windows.ApplicationModel.StartupTask")
        statiche = c_void_p()
        try:
            self.combase.RoGetActivationFactory(nome, _guid(_IID_STATICHE), byref(statiche))
        finally:
            self.combase.WindowsDeleteString(nome)
        try:
            chiave = self.stringa(ID_ATTIVITA)
            operazione = c_void_p()
            try:
                _metodo(statiche, 7, c_void_p, POINTER(c_void_p))(statiche, chiave, byref(operazione))   # GetAsync
            finally:
                self.combase.WindowsDeleteString(chiave)
            try:
                self.attendi(operazione)
                attivita = c_void_p()
                _metodo(operazione, 8, POINTER(c_void_p))(operazione, byref(attivita))            # GetResults
                return attivita
            finally:
                _rilascia(operazione)
        finally:
            _rilascia(statiche)


def _stato(rt, attivita):
    valore = c_int(0)
    _metodo(attivita, 8, POINTER(c_int))(attivita, byref(valore))                 # get_State
    return valore.value


def _nel_filo(lavoro):
    """Esegue `lavoro(rt, attivita)` in un filo con il suo apartment WinRT."""
    esito = {}

    def corri():
        try:
            rt = _WinRT()
            attivita = rt.attivita()
            try:
                esito["valore"] = lavoro(rt, attivita)
            finally:
                _rilascia(attivita)
        except Exception as errore:            # noqa: BLE001 - finisce in esito, chi chiama decide
            esito["errore"] = errore

    filo = threading.Thread(target=corri, name="tk-widget-avvio", daemon=True)
    filo.start()
    filo.join(15)
    if "errore" in esito:
        raise esito["errore"]
    if "valore" not in esito:
        raise TimeoutError("StartupTask: Windows non ha risposto")
    return esito["valore"]


def stato():
    """Stato dell'avvio con Windows (SPENTO, SPENTO_DALL_UTENTE, ACCESO, …)."""
    return _nel_filo(_stato)


def acceso(valore=None):
    return (stato() if valore is None else valore) in (ACCESO, ACCESO_DAI_CRITERI)


def accendi():
    """Chiede a Windows di accendere l'avvio. Torna lo stato dopo la richiesta: se l'utente l'aveva spento
    dalle impostazioni di Windows resta SPENTO_DALL_UTENTE."""
    def lavoro(rt, attivita):
        operazione = c_void_p()
        _metodo(attivita, 6, POINTER(c_void_p))(attivita, byref(operazione))     # RequestEnableAsync
        try:
            rt.attendi(operazione)
            valore = c_int(0)
            _metodo(operazione, 8, POINTER(c_int))(operazione, byref(valore))    # GetResults
            return valore.value
        finally:
            _rilascia(operazione)
    return _nel_filo(lavoro)


def spegni():
    def lavoro(rt, attivita):
        _metodo(attivita, 7)(attivita)                                            # Disable
        return _stato(rt, attivita)
    return _nel_filo(lavoro)


def apri_impostazioni_windows():
    """Pagina Impostazioni > App > Avvio, dove l'utente può riaccenderlo."""
    import os
    try:
        os.startfile(IMPOSTAZIONI_WINDOWS)
    except OSError:
        pass
