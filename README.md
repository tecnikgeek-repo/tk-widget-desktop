# tk-widget

Riquadri sul lato dello schermo che raccontano come sta il computer: processore, memoria, dischi,
rete, programmi più voraci e dati del sistema. Come i gadget della barra laterale di Windows Vista,
rifatti con la grafica dei software TecnikGeek: vetro scuro, aurora e numeri che scivolano.

Per **Windows, Mac e Linux**. Scritto in Python con PySide6 (Qt) e psutil.

## Cosa mostra

| Riquadro | Cosa dice |
|----------|-----------|
| Orologio | Ora, secondi e data per esteso |
| Processore | Uso totale in un anello, nome, frequenza, gradi (se il computer li dice), una colonna per nucleo, andamento dell'ultimo minuto |
| Memoria | Usata e libera, barra, file di scambio |
| Dischi | Spazio libero di ogni disco e attività di lettura/scrittura |
| Rete | Velocità in giù e in su, totali, andamento |
| Programmi | I cinque che consumano più processore, con la memoria occupata |
| Scheda video | Uso, memoria e gradi (schede NVIDIA) |
| Sistema | Nome del computer, sistema, da quanto è acceso, batteria |

## Come si comporta

- Si aggancia al bordo **destro** o **sinistro** dello schermo scelto.
- Su Windows può **riservarsi lo spazio**: le finestre ingrandite si fermano prima e non le finiscono sotto.
- Può restare **sempre in primo piano** o **ritirarsi da sola** sul bordo e tornare quando avvicini il mouse.
- Larghezza, trasparenza, ordine dei riquadri e frequenza delle letture si cambiano dalle impostazioni,
  e si vedono subito.
- Resta vicino all'orologio con la sua icona: da lì si nasconde, si apre o si chiude.

## Attenzione al consumo

Un programma che guarda il computer non deve pesare sul computer:

- su Windows l'elenco dei programmi si legge in **una sola chiamata di sistema** (3 ms invece di 190);
- il vetro dei riquadri, il fondo della barra e i grafici si disegnano una volta e poi si riusano;
- i riquadri spenti non vengono nemmeno letti.

Sul box (Intel i5-7500T, 4 nuclei) con tutti i riquadri accesi: circa **1,3% del processore**.

## Avvio

```bash
python run.py                  # barra e icona vicino all'orologio
python run.py --impostazioni   # apre anche le impostazioni
python run.py --collaudo 12    # prova tutto per 12 secondi e racconta cosa ha letto
python run.py --foto fuori.png 300 1040 --vere   # fotografia della barra
```

## Licenza

AGPL-3.0-or-later — vedi [COPYING](COPYING). © 2026 Pietro De Filippis (TecnikGeek).
