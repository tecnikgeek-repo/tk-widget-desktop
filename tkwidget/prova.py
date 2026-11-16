"""Dati finti per guardare la barra senza aspettare le letture vere (prove e fotografie)."""
import math
import time


def _serie(frequenza, base, ampiezza, giro):
    return [base + ampiezza * (0.5 + 0.5 * math.sin((giro + i) / frequenza)) for i in range(60)]


def stato_finto(giro=0):
    onda = lambda f, b, a: b + a * (0.5 + 0.5 * math.sin(giro / f))
    core = [onda(3 + i, 30, 28) for i in range(8)]
    return {
        "quando": time.time(),
        "cpu": {"uso": sum(core) / len(core), "core": core, "logici": 8, "fisici": 4,
                "nome": "Intel Core i5-7500 @ 3.40GHz", "mhz": 3401, "mhz_max": 3400, "gradi": 52.0},
        "memoria": {"usata": 9_650_000_000, "totale": 16_000_000_000, "percento": 60.3,
                    "disponibile": 6_350_000_000, "scambio_usato": 1_200_000_000,
                    "scambio_totale": 16_000_000_000, "scambio_percento": 7.5},
        "dischi": [{"nome": "C:", "percorso": "C:\\", "usato": 180_000_000_000,
                    "totale": 480_000_000_000, "percento": 37.5},
                   {"nome": "D:", "percorso": "D:\\", "usato": 890_000_000_000,
                    "totale": 1_000_000_000_000, "percento": 89.0}],
        "disco_io": {"lettura": 4_200_000, "scrittura": 820_000},
        "rete": {"giu": 2_400_000, "su": 310_000, "giu_totale": 48_000_000_000, "su_totale": 7_300_000_000},
        "processi": {"quanti": 214,
                     "cpu": [{"nome": "chrome.exe", "cpu": 12.4, "memoria": 1_420_000_000},
                             {"nome": "claude.exe", "cpu": 7.8, "memoria": 640_000_000},
                             {"nome": "python.exe", "cpu": 4.1, "memoria": 180_000_000},
                             {"nome": "explorer.exe", "cpu": 1.2, "memoria": 96_000_000},
                             {"nome": "Dropbox.exe", "cpu": 0.8, "memoria": 320_000_000}],
                     "memoria": []},
        "sistema": {"computer": "TK-BOX", "sistema": "Windows 11", "acceso_da": 3600 * 29,
                    "batteria": None, "gpu": None},
        "storia": {chiave: _serie(f, b, a, giro)
                   for chiave, f, b, a in (("cpu", 7, 35, 30), ("memoria", 11, 58, 6),
                                           ("giu", 5, 900_000, 1_800_000), ("su", 9, 180_000, 300_000),
                                           ("disco", 6, 1_000_000, 3_000_000))},
    }
