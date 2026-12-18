"""Lettura dello stato del computer: processore, memoria, dischi, rete, processi, batteria, GPU.

Tutto quello che costa tempo (dischi, temperature, GPU) viene letto con meno frequenza e in un thread
suo, così la barra resta sempre fluida. Funziona su Windows, Mac e Linux: quello che un sistema non sa
dire semplicemente non compare.
"""
import os
import platform
import socket
import subprocess
import sys
import time

import psutil
from PySide6.QtCore import QThread, Signal

IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")

STORIA = 60          # quanti campioni tiene ogni grafico
OGNI_PROCESSI = 4    # cicli tra una classifica dei processi e l'altra (costa più di tutto il resto)
OGNI_DISCHI = 10
OGNI_LENTI = 5       # temperature, batteria, GPU

_SENZA_FINESTRA = {"creationflags": 0x08000000} if IS_WIN else {}


def _ripulisci(nome):
    """«Intel(R) Core(TM) i5-7500T CPU @ 2.70GHz» → «Intel Core i5-7500T»: la frequenza si vede già."""
    import re
    nome = nome.replace("(R)", "").replace("(TM)", "").replace("(r)", "").replace("(tm)", "")
    nome = re.sub(r"\s*@.*$", "", nome)
    nome = re.sub(r"\b(CPU|Processor|Processore)\b", " ", nome, flags=re.I)
    nome = re.sub(r"\s*\d+-Core\b", "", nome, flags=re.I)
    return re.sub(r"\s{2,}", " ", nome).strip(" ·-")


def nome_processore():
    try:
        if IS_WIN:
            import winreg
            chiave = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                    r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            with chiave:
                return _ripulisci(winreg.QueryValueEx(chiave, "ProcessorNameString")[0])
        if IS_MAC:
            fuori = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                                   capture_output=True, text=True, timeout=5)
            if fuori.returncode == 0:
                return _ripulisci(fuori.stdout)
        if IS_LINUX:
            with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as fh:
                for riga in fh:
                    if riga.lower().startswith("model name"):
                        return _ripulisci(riga.split(":", 1)[1])
    except Exception:
        pass
    from tkwidget.lingua import T
    return _ripulisci(platform.processor()) or T("Processore")


def nome_sistema():
    if IS_WIN:
        versione = platform.version().split(".")
        nome = "Windows 11" if len(versione) > 2 and versione[2].isdigit() and int(versione[2]) >= 22000 \
            else f"Windows {platform.release()}"
        return nome
    if IS_MAC:
        return "macOS " + platform.mac_ver()[0]
    try:
        with open("/etc/os-release", "r", encoding="utf-8") as fh:
            for riga in fh:
                if riga.startswith("PRETTY_NAME="):
                    return riga.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return "Linux " + platform.release()


def _temperatura():
    """Gradi del processore, o None se il sistema non li dice."""
    try:
        letture = getattr(psutil, "sensors_temperatures", lambda: {})() or {}
    except Exception:
        letture = {}
    for preferita in ("coretemp", "k10temp", "cpu_thermal", "acpitz", "zenpower", "soc_thermal"):
        for nome, valori in letture.items():
            if nome == preferita and valori:
                return round(max(v.current for v in valori if v.current), 1)
    for valori in letture.values():
        caldi = [v.current for v in valori if v.current and 10 < v.current < 125]
        if caldi:
            return round(max(caldi), 1)
    if IS_WIN:
        return _temperatura_windows()
    return None


_temp_win_possibile = IS_WIN


def _temperatura_windows():
    """Windows non ha un'interfaccia comune: si prova la zona termica ACPI, che su molti PC non risponde."""
    global _temp_win_possibile
    if not _temp_win_possibile:
        return None
    try:
        fuori = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "(Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature "
             "-ErrorAction Stop | Measure-Object -Property CurrentTemperature -Maximum).Maximum"],
            capture_output=True, text=True, timeout=12, **_SENZA_FINESTRA)
        valore = fuori.stdout.strip()
        if fuori.returncode == 0 and valore.isdigit():
            gradi = round(int(valore) / 10 - 273.15, 1)
            if 10 < gradi < 125:
                return gradi
    except Exception:
        pass
    _temp_win_possibile = False
    return None


_gpu_possibile = True


def _gpu():
    """Scheda video NVIDIA, se c'è nvidia-smi. Le altre non si leggono allo stesso modo: si lascia perdere."""
    global _gpu_possibile
    if not _gpu_possibile:
        return None
    try:
        fuori = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
             "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=8, **_SENZA_FINESTRA)
        if fuori.returncode != 0 or not fuori.stdout.strip():
            raise RuntimeError("niente GPU")
        pezzi = [p.strip() for p in fuori.stdout.strip().splitlines()[0].split(",")]
        return {"nome": pezzi[0], "uso": float(pezzi[1]), "usata_mb": float(pezzi[2]),
                "totale_mb": float(pezzi[3]), "gradi": float(pezzi[4])}
    except Exception:
        _gpu_possibile = False
        return None


def _dischi():
    voci = []
    visti = set()
    for parte in psutil.disk_partitions(all=False):
        if IS_WIN and "cdrom" in (parte.opts or ""):
            continue
        if parte.fstype in ("squashfs", "overlay", "tmpfs", "devtmpfs"):
            continue
        try:
            uso = psutil.disk_usage(parte.mountpoint)
        except (PermissionError, OSError):
            continue
        if uso.total < 1_000_000_000:        # chiavette di servizio e partizioni di sistema
            continue
        chiave = (uso.total, uso.used)
        if chiave in visti:
            continue
        visti.add(chiave)
        etichetta = parte.mountpoint.rstrip("\\") if IS_WIN else \
            (os.path.basename(parte.mountpoint.rstrip("/")) or "/")
        voci.append({"nome": etichetta, "percorso": parte.mountpoint, "usato": uso.used,
                     "totale": uso.total, "percento": uso.percent})
    return voci[:4]


class _ProcessiWindows:
    """Elenco dei programmi letto in una volta sola da NtQuerySystemInformation.

    Chiedendo i tempi a psutil, Windows apre un collegamento a ognuno dei 200 processi: quasi due
    decimi di secondo ogni volta. Questa strada costa un paio di millesimi e dà gli stessi numeri.
    """

    POSSIBILE = IS_WIN

    def __init__(self):
        import ctypes
        self.ctypes = ctypes
        self.ntdll = ctypes.WinDLL("ntdll")
        self.spazio = 512 * 1024
        self.prima = {}
        self.quando = None

    def leggi(self, core_logici):
        import struct
        ctypes = self.ctypes
        for _ in range(6):
            riserva = ctypes.create_string_buffer(self.spazio)
            serve = ctypes.c_ulong(0)
            esito = self.ntdll.NtQuerySystemInformation(5, riserva, self.spazio, ctypes.byref(serve))
            if esito == 0:
                break
            if esito & 0xFFFFFFFF == 0xC0000004:      # il posto non bastava
                self.spazio = max(serve.value + 64 * 1024, self.spazio * 2)
                continue
            raise OSError(f"NtQuerySystemInformation: {esito:#x}")
        else:
            raise OSError("elenco dei programmi troppo grande")

        grezzo = riserva.raw
        base = ctypes.addressof(riserva)
        adesso = time.monotonic()
        passati = (adesso - self.quando) if self.quando else None
        self.quando = adesso

        adesso_tempi = {}
        voci = []
        posizione = 0
        while True:
            (prossimo,) = struct.unpack_from("<I", grezzo, posizione)
            utente, nucleo = struct.unpack_from("<qq", grezzo, posizione + 40)
            (lunghezza,) = struct.unpack_from("<H", grezzo, posizione + 56)
            (puntatore,) = struct.unpack_from("<Q", grezzo, posizione + 64)
            (pid,) = struct.unpack_from("<Q", grezzo, posizione + 80)
            (memoria,) = struct.unpack_from("<Q", grezzo, posizione + 144)
            nome = ctypes.wstring_at(puntatore, lunghezza // 2) if puntatore and lunghezza else ""
            tempo = (utente + nucleo) / 10_000_000.0      # unità da 100 ns
            adesso_tempi[pid] = tempo
            if nome and nome.lower() not in ("system idle process", "idle"):
                quota = 0.0
                if passati:
                    quota = max(0.0, tempo - self.prima.get(pid, tempo)) / passati / core_logici * 100
                voci.append({"nome": nome, "cpu": quota, "memoria": memoria})
            if not prossimo:
                break
            posizione += prossimo
        self.prima = adesso_tempi
        return voci, len(adesso_tempi)


_elenco_windows = _ProcessiWindows() if IS_WIN else None


def _processi(core_logici):
    """I programmi che consumano di più: percentuale rapportata a tutto il processore."""
    global _elenco_windows
    if _elenco_windows is not None:
        try:
            voci, quanti = _elenco_windows.leggi(core_logici)
            return _classifica(voci, quanti)
        except Exception:
            _elenco_windows = None      # qualcosa non va: si torna alla strada normale
    elenco = []
    for proc in psutil.process_iter(["name", "cpu_percent", "memory_info"]):
        try:
            info = proc.info
            cpu = (info.get("cpu_percent") or 0) / max(1, core_logici)
            memoria = info["memory_info"].rss if info.get("memory_info") else 0
            nome = info.get("name") or "?"
            if nome.lower() in ("system idle process", "idle"):
                continue
            elenco.append({"nome": nome, "cpu": cpu, "memoria": memoria})
        except (psutil.NoSuchProcess, psutil.AccessDenied, AttributeError):
            continue
    return _classifica(elenco, len(elenco))


def _classifica(voci, quanti):
    """Mette insieme i processi con lo stesso nome e tiene i primi cinque."""
    uniti = {}
    for voce in voci:
        riga = uniti.setdefault(voce["nome"], {"nome": voce["nome"], "cpu": 0.0, "memoria": 0})
        riga["cpu"] += voce["cpu"]
        riga["memoria"] += voce["memoria"]
    tutti = list(uniti.values())
    return {"cpu": sorted(tutti, key=lambda v: v["cpu"], reverse=True)[:5],
            "memoria": sorted(tutti, key=lambda v: v["memoria"], reverse=True)[:5],
            "quanti": quanti}


class Campionatore(QThread):
    """Legge lo stato del computer a intervalli regolari e lo manda alla barra."""
    letto = Signal(dict)

    def __init__(self, intervallo=1.0, attivi=None, parent=None):
        super().__init__(parent)
        self.intervallo = max(0.5, float(intervallo))
        self.attivi = set(attivi) if attivi else None    # None = leggi tutto
        self._vivo = True
        self.core_logici = psutil.cpu_count(logical=True) or 1
        self.core_fisici = psutil.cpu_count(logical=False) or self.core_logici
        self.processore = nome_processore()
        self.sistema = nome_sistema()
        self.computer = socket.gethostname()
        self.storia = {"cpu": [], "memoria": [], "giu": [], "su": [], "disco": []}
        self._stato = {}

    def ferma(self):
        self._vivo = False

    def cambia_intervallo(self, secondi):
        self.intervallo = max(0.5, float(secondi))

    def cambia_riquadri(self, elenco):
        """Quello che non si vede non si legge nemmeno: il riquadro spento non costa niente."""
        self.attivi = set(elenco or [])

    def serve(self, chiave):
        return self.attivi is None or chiave in self.attivi

    # ------------------------------------------------------------ ciclo
    def run(self):
        psutil.cpu_percent(percpu=True)      # primo giro a vuoto: la differenza parte da qui
        rete_prima = psutil.net_io_counters()
        disco_prima = psutil.disk_io_counters()
        quando_prima = time.monotonic()
        giro = 0
        processi = {"cpu": [], "memoria": [], "quanti": len(psutil.pids())}
        dischi = _dischi()
        lenti = {"gradi": None, "batteria": None, "gpu": None}

        while self._vivo:
            time.sleep(self.intervallo)
            if not self._vivo:
                break
            adesso = time.monotonic()
            passati = max(0.001, adesso - quando_prima)
            quando_prima = adesso
            try:
                per_core = psutil.cpu_percent(percpu=True)
                cpu = sum(per_core) / len(per_core) if per_core else 0.0
                memoria = psutil.virtual_memory()
                scambio = psutil.swap_memory()
                rete = psutil.net_io_counters() if self.serve("rete") else rete_prima
                disco = psutil.disk_io_counters() if self.serve("dischi") else disco_prima
            except Exception:
                continue

            giu = max(0, rete.bytes_recv - rete_prima.bytes_recv) / passati
            su = max(0, rete.bytes_sent - rete_prima.bytes_sent) / passati
            rete_prima = rete
            if disco and disco_prima:
                lettura = max(0, disco.read_bytes - disco_prima.read_bytes) / passati
                scrittura = max(0, disco.write_bytes - disco_prima.write_bytes) / passati
            else:
                lettura = scrittura = 0.0
            disco_prima = disco

            if giro % OGNI_PROCESSI == 0 and self.serve("processi"):
                try:
                    processi = _processi(self.core_logici)
                except Exception:
                    pass
            if giro % OGNI_DISCHI == 0 and self.serve("dischi"):
                try:
                    dischi = _dischi()
                except Exception:
                    pass
            if giro % OGNI_LENTI == 0:
                try:
                    batteria = psutil.sensors_battery() if self.serve("sistema") else None
                except Exception:
                    batteria = None
                lenti = {"gradi": _temperatura() if self.serve("cpu") else None,
                         "batteria": None if batteria is None else
                         {"percento": batteria.percent, "collegata": bool(batteria.power_plugged),
                          "resta": batteria.secsleft if batteria.secsleft and batteria.secsleft > 0 else None},
                         "gpu": _gpu() if (self.serve("gpu") or self.serve("sistema")) else None}
            giro += 1

            try:
                frequenza = psutil.cpu_freq()
            except Exception:
                frequenza = None

            for chiave, valore in (("cpu", cpu), ("memoria", memoria.percent), ("giu", giu), ("su", su),
                                   ("disco", lettura + scrittura)):
                serie = self.storia[chiave]
                serie.append(valore)
                del serie[:-STORIA]

            self._stato = {
                "quando": time.time(),
                "cpu": {"uso": cpu, "core": per_core, "logici": self.core_logici, "fisici": self.core_fisici,
                        "nome": self.processore, "mhz": (frequenza.current if frequenza else 0),
                        "mhz_max": (frequenza.max if frequenza else 0), "gradi": lenti["gradi"]},
                "memoria": {"usata": memoria.used, "totale": memoria.total, "percento": memoria.percent,
                            "disponibile": memoria.available,
                            "scambio_usato": scambio.used, "scambio_totale": scambio.total,
                            "scambio_percento": scambio.percent},
                "dischi": dischi,
                "disco_io": {"lettura": lettura, "scrittura": scrittura},
                "rete": {"giu": giu, "su": su, "giu_totale": rete.bytes_recv, "su_totale": rete.bytes_sent},
                "processi": processi,
                "sistema": {"computer": self.computer, "sistema": self.sistema,
                            "acceso_da": time.time() - psutil.boot_time(),
                            "batteria": lenti["batteria"], "gpu": lenti["gpu"]},
                "storia": {k: list(v) for k, v in self.storia.items()},
            }
            self.letto.emit(self._stato)
