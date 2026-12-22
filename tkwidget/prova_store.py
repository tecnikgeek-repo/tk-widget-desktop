"""Collaudo della versione Store dentro il suo pacchetto: run.py --prova-store <prima|dopo> <cartella>.

Scrive <fase>.json nella cartella. Lo usa .github/workflows/store-prova.yml."""
import json
import os
import time
import traceback


def run(app, programma, fase, cartella):
    import ctypes
    from tkwidget import VERSION, avvio_store, store
    from tkwidget.lingua import LINGUA
    from tkwidget.pannelli import Liberatore
    from tkwidget.sensori import _temperatura
    from tkwidget.util import Impostazioni, avvio_automatico, data_dir, installa_voce_menu
    esito = {"fase": fase, "versione": VERSION, "lingua": LINGUA, "dati": data_dir(),
             "amministratore": bool(ctypes.windll.shell32.IsUserAnAdmin())}

    def prova(nome, f):
        try:
            esito[nome] = f()
        except Exception:
            esito[nome] = "ERRORE " + traceback.format_exc()[-700:]

    def attendi(secondi, finche=lambda: False):
        fine = time.monotonic() + secondi
        while time.monotonic() < fine and not finche():
            app.processEvents()
            time.sleep(0.05)

    prova("da_store", store.da_store)
    prova("id_app", store.id_app)
    prova("eseguibile", store.eseguibile)
    def icona():
        from tkwidget import tk_icona_store
        if not tk_icona_store.id_app():
            return False
        percorso = tk_icona_store.crea("tk-widget-prova", "prova")
        esiste = os.path.exists(percorso)
        if esiste:
            os.remove(percorso)
        return esiste
    prova("icona_desktop", icona)
    prova("niente_collegamenti", lambda: installa_voce_menu() is False and not os.path.exists(os.path.join(
        os.environ["APPDATA"], "Microsoft", "Windows", "Start Menu", "Programs", "tk-widget.lnk")))

    def letture():
        attendi(20, lambda: bool(programma.campionatore._stato))
        stato = programma.campionatore._stato
        return bool(stato["memoria"]["totale"] and stato["dischi"] and stato["processi"]["quanti"])
    prova("letture", letture)
    prova("gradi", _temperatura)          # None = il sistema non li dice: il programma non li mostra

    def libera():
        fatto = []
        filo = Liberatore()
        filo.finito.connect(lambda liberati, toccati: fatto.append(toccati))
        filo.start()
        attendi(20, lambda: bool(fatto))
        filo.wait(5000)
        return bool(fatto and fatto[0] > 0)
    prova("libera_memoria", libera)

    if fase == "prima":
        prova("impostazioni_della_versione_del_sito", lambda: programma.imp["larghezza"] == 333 and LINGUA == "it")
        prova("avvio_spento_di_serie", lambda: avvio_store.stato() == avvio_store.SPENTO)
        prova("avvio_acceso", lambda: avvio_automatico(True) and avvio_automatico())
        prova("avvio_spento", lambda: not avvio_automatico(False) and not avvio_automatico())
        prova("avvio_riacceso", lambda: avvio_automatico(True))

        def scrivi():
            programma.imp["larghezza"] = 345
            return Impostazioni()["larghezza"] == 345
        prova("scrive_dati", scrivi)
    else:
        prova("dati_conservati", lambda: programma.imp["larghezza"] == 345)
        prova("avvio_conservato", avvio_automatico)
    with open(os.path.join(cartella, fase + ".json"), "w", encoding="utf-8") as fh:
        json.dump(esito, fh, ensure_ascii=False, indent=1)
    programma.esci()
    return 0
