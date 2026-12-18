"""Lingua del programma. I testi nel codice sono in italiano: T("Impostazioni") dà la traduzione di lingue.py.

    T("Impostazioni…")             spazi e puntini finali restano fuori dalla traduzione
    T("Apri {0}", "C:")            con argomenti il testo è un modello per str.format

Una traduzione che manca resta in italiano (tests/prova_lingue.py le elenca). La lingua si legge all'avvio
dal file delle impostazioni («lingua»: auto oppure il codice)."""
import json
import os
import re

# italiano sempre in fondo all'elenco
LINGUE = (("en", "English"), ("fr", "Français"), ("es", "Español"), ("ru", "Русский"), ("zh", "中文"),
          ("it", "Italiano"))
CODICI = tuple(c for c, _ in LINGUE)
QT = {"en": "en_US", "fr": "fr_FR", "es": "es_ES", "ru": "ru_RU", "zh": "zh_CN", "it": "it_IT"}
_PEZZI = re.compile(r"^(\s*)(.*?)(\s*)$", re.S)


def _file():
    from tkwidget.util import data_dir
    return os.path.join(data_dir(), "impostazioni.json")


def _leggi():
    try:
        with open(_file(), encoding="utf-8") as fh:
            dati = json.load(fh)
        return dati if isinstance(dati, dict) else {}
    except (OSError, ValueError):
        return None


def di_sistema():
    """Prima lingua di Windows (o del Mac, o di Linux) fra quelle disponibili; altrimenti inglese."""
    from PySide6.QtCore import QLocale
    for nome in QLocale.system().uiLanguages():
        codice = nome.replace("_", "-").split("-")[0].lower()
        if codice in CODICI:
            return codice
    return "en"


def scelta():
    """«auto» oppure il codice scelto. Chi usava già tk-widget prima delle traduzioni resta in italiano."""
    dati = _leggi()
    v = (dati or {}).get("lingua", "")
    if v != "auto" and v not in CODICI:
        v = "it" if dati is not None else "auto"      # impostazioni già presenti = programma già usato
        scegli(v)
    return v


def scegli(codice):
    """Scrive la scelta nel file delle impostazioni (le altre voci restano come sono)."""
    dati = _leggi() or {}
    dati["lingua"] = codice
    try:
        with open(_file(), "w", encoding="utf-8") as fh:
            json.dump(dati, fh, ensure_ascii=False, indent=1)
    except OSError:
        pass


def effettiva(codice):
    return di_sistema() if codice == "auto" else codice


def _iniziale():
    prova = os.environ.get("TKWIDGET_LINGUA", "")  # collaudi e schermate
    if prova in CODICI:
        return prova
    return effettiva(scelta())


LINGUA = _iniziale()


def _catalogo(codice):
    if codice == "it":
        return {}
    from tkwidget.lingue import ORDINE, TESTI
    i = ORDINE.index(codice)
    return {it: voci[i] for it, voci in TESTI.items()}


_TESTI = _catalogo(LINGUA)


def cerca(testo, catalogo):
    """Traduzione di `testo`, None se manca."""
    if testo in catalogo:
        return catalogo[testo]
    prima, nucleo, dopo = _PEZZI.match(testo).groups()
    if nucleo in catalogo:
        return prima + catalogo[nucleo] + dopo
    if nucleo.endswith("…") and nucleo[:-1] in catalogo:
        return prima + catalogo[nucleo[:-1]] + "…" + dopo
    return None


def T(testo, *valori):
    if LINGUA != "it":
        testo = cerca(testo, _TESTI) or testo
    return testo.format(*valori) if valori else testo


def in_lingua(testo, codice):
    """Un testo in una lingua diversa da quella in uso."""
    return cerca(testo, _catalogo(codice)) or testo


# ---------------------------------------------------------------- date e numeri
def locale():
    from PySide6.QtCore import QLocale
    return QLocale(QT[LINGUA])


def data(quando=None):
    """Data breve come si scrive nella lingua del programma (18/12/2026, 18.12.2026, 2026-12-18…)."""
    import time
    return time.strftime({"en": "%d %b %Y", "zh": "%Y-%m-%d", "ru": "%d.%m.%Y"}.get(LINGUA, "%d/%m/%Y"),
                         quando or time.localtime())


def _qdate(quando):
    from PySide6.QtCore import QDate
    return QDate(quando.tm_year, quando.tm_mon, quando.tm_mday)


def giorno_e_mese(quando, anno=False):
    """«lunedì 18 dicembre», «Monday 18 December», «12月18日 星期一»… con l'anno se serve."""
    modello = {"zh": "M月d日 dddd", "en": "dddd d MMMM", "ru": "dddd, d MMMM", "es": "dddd, d 'de' MMMM",
               "fr": "dddd d MMMM"}.get(LINGUA, "dddd d MMMM")
    if anno:
        modello = {"zh": "yyyy年M月d日 dddd", "en": "dddd d MMMM yyyy", "ru": "dddd, d MMMM yyyy",
                   "es": "dddd, d 'de' MMMM 'de' yyyy", "fr": "dddd d MMMM yyyy"}.get(LINGUA, "dddd d MMMM yyyy")
    return locale().toString(_qdate(quando), modello)


def mese_e_anno(mese, anno):
    """Intestazione del calendario: «Dicembre 2026», «2026年12月»."""
    from PySide6.QtCore import QLocale
    if LINGUA == "zh":
        return f"{anno}年{mese}月"
    nome = locale().standaloneMonthName(mese, QLocale.FormatType.LongFormat)
    return f"{nome[:1].upper()}{nome[1:]} {anno}"


def giorni_brevi():
    """Le sette intestazioni del calendario, da lunedì: LU MA ME…, MO TU WE…, 一 二 三…"""
    from PySide6.QtCore import QLocale
    l = locale()
    if LINGUA == "zh":
        return [l.standaloneDayName(i, QLocale.FormatType.NarrowFormat) for i in range(1, 8)]
    return [l.standaloneDayName(i, QLocale.FormatType.ShortFormat).rstrip(".")[:2].upper() for i in range(1, 8)]


def numero(valore, decimali=0):
    """Numero con separatori della lingua (1.234,5 · 1,234.5 · 1 234,5)."""
    return locale().toString(float(valore), "f", decimali)


def decimale(testo):
    """Virgola o punto nei numeri già scritti col punto."""
    return testo if LINGUA in ("en", "zh") else testo.replace(".", ",")


# unità come le scrive Windows nella stessa lingua (Esplora file: Ko/Mo in francese, КБ/МБ in russo)
UNITA = {"fr": ("o", "Ko", "Mo", "Go", "To"), "ru": ("Б", "КБ", "МБ", "ГБ", "ТБ")}.get(
    LINGUA, ("B", "KB", "MB", "GB", "TB"))
AL_SECONDO = "/с" if LINGUA == "ru" else "/s"

# cinese semplificato: senza, Windows può scegliere un carattere giapponese
FAMIGLIE_CINESI = ["Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC"] if LINGUA == "zh" else []
CINESE_CSS = "".join(f'"{f}",' for f in FAMIGLIE_CINESI)
