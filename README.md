<!-- README generato da Dropbox/CLAUDE/dev/agpl-rollout/readme/genera_readme.py: modificare lì -->
<div align="center">

<img src="docs/vetrina.png" alt="tk-widget: Il tuo computer a colpo d'occhio, sul lato dello schermo." width="100%">

<br><br>

<a href="https://pietrodefilippis.it/scarica-programma/tk-widget/windows/"><img alt="Scarica per Windows" src="https://img.shields.io/badge/%E2%AC%87%20%20Windows-scarica%20gratis-0078D4?style=for-the-badge&logo=windows&logoColor=white"></a> &nbsp; <a href="https://pietrodefilippis.it/scarica-programma/tk-widget/mac/"><img alt="Scarica per macOS" src="https://img.shields.io/badge/%E2%AC%87%20%20macOS-scarica%20gratis-111111?style=for-the-badge&logo=apple&logoColor=white"></a> &nbsp; <a href="https://pietrodefilippis.it/scarica-programma/tk-widget/linux/"><img alt="Scarica per Linux" src="https://img.shields.io/badge/%E2%AC%87%20%20Linux-scarica%20gratis-E95420?style=for-the-badge&logo=linux&logoColor=white"></a> &nbsp; <a href="https://pietrodefilippis.it/donazione/"><img alt="Offrimi un caffè" src="https://img.shields.io/badge/%E2%98%95%20%20Offrimi%20un%20caff%C3%A8-facoltativo-f59e0b?style=for-the-badge"></a>

<br><br>

<a href="COPYING"><img alt="Licenza AGPL-3.0" src="https://img.shields.io/badge/licenza-AGPL--3.0-16a34a?style=for-the-badge"></a> <img alt="Windows" src="https://img.shields.io/badge/Windows-10%20%C2%B7%2011-0078D4?style=for-the-badge&logo=windows&logoColor=white"> <img alt="macOS" src="https://img.shields.io/badge/macOS-Intel%20%C2%B7%20Apple%20Silicon-111111?style=for-the-badge&logo=apple&logoColor=white"> <img alt="Linux" src="https://img.shields.io/badge/Linux-Ubuntu%20e%20Debian-E95420?style=for-the-badge&logo=linux&logoColor=white"> <img alt="Versione" src="https://img.shields.io/github/v/tag/tecnikgeek-repo/tk-widget-desktop?label=versione&style=for-the-badge&color=8b5cf6"> <img alt="Zero pubblicità" src="https://img.shields.io/badge/pubblicit%C3%A0-zero-0f172a?style=for-the-badge">

<br>

### Il tuo computer a colpo d'occhio, sul lato dello schermo.

Processore, memoria, dischi, rete e programmi in riquadri di vetro: nella barra laterale o sparsi sul desktop, come i gadget di Windows Vista.

</div>

---

## ✨ Cosa fa

<table>
<tr>
<td width="50%" valign="top">

### 📊&nbsp; Tutto a colpo d'occhio
Processore (anche nucleo per nucleo), memoria, dischi, rete, programmi più esigenti, scheda video e dati del computer.

</td>
<td width="50%" valign="top">

### 🧲&nbsp; Dove vuoi tu
Barra agganciata a destra o a sinistra, oppure riquadri staccati e appoggiati dove ti servono sul desktop.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🖱️&nbsp; Un clic e fa qualcosa
L'orologio apre il calendario, la memoria la libera davvero, i dischi si aprono, la rete mostra le schede con gli indirizzi.

</td>
<td width="50%" valign="top">

### 🪶&nbsp; Leggero per davvero
L'elenco dei programmi si legge in una sola chiamata di sistema: circa l'1% del processore con tutti i riquadri accesi.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🖥️&nbsp; Si riserva il suo spazio
Su Windows le finestre ingrandite si fermano prima e non finiscono sotto la barra, come la barra laterale di Vista.

</td>
<td width="50%" valign="top">

### 🎨&nbsp; Come piace a te
Larghezza, trasparenza, quali riquadri mostrare e in che ordine, ogni quanto leggere: tutto si vede subito.

</td>
</tr>
</table>

## 🖥️ Com'è fatto

<div align="center">
<img src="docs/screenshot.png" alt="tk-widget in funzione" width="100%">
</div>

## 🔒 I tuoi dati

tk-widget guarda **solo il tuo computer** e non manda niente a nessuno: nessun dato esce, nemmeno il nome dei programmi aperti. Le impostazioni restano nella cartella «Dati» accanto al programma.

| Resta sul tuo computer | Va in rete (e perché) |
|---|---|
| Le letture del computer, che restano sullo schermo | Controllo degli aggiornamenti su pietrodefilippis.it |
| Le impostazioni e la posizione dei riquadri | Statistiche anonime (nome, versione, sistema), solo se le accetti |

Nessuna pubblicità, nessun account da creare. Le statistiche anonime partono **solo se le accetti** al primo avvio
(si cambiano quando vuoi). Gli aggiornamenti sono **firmati digitalmente**: il programma installa solo quelli
pubblicati dall'autore.

## 📥 Installazione

- **Windows 10 / 11** — scarica lo ZIP, estrailo e fai doppio clic su **«Installa tk-widget.cmd»**: si installa per te soltanto, senza permessi di amministratore, e si aggiunge al menu Start. Niente setup.exe: così il *Controllo intelligente delle app* di Windows 11 non ha nulla da bloccare.
- **Portatile** — dalla stessa cartella, «Avvia tk-widget.cmd» lo fa partire senza installare niente: funziona anche da una chiavetta USB, con le impostazioni accanto.
- **macOS** (Intel o Apple Silicon) — apri il `.dmg` e trascina l'app in *Applicazioni*. Al primo avvio: clic destro sull'app → *Apri*.
- **Linux** (Ubuntu 22.04 o più recente, Debian 12 o più recente, 64 bit) — scarica il file `.deb` e aprilo con un doppio clic: si apre App Center, premi «Installa» (da Terminale: `sudo apt install ./nome-del-file.deb`). Il programma si aggiorna da solo e chiede la password del computer per installare la versione nuova.

Gli aggiornamenti arrivano da soli: quando esce una versione nuova il programma te lo propone.

<details>
<summary><b>🛠️ Avviarlo dal codice sorgente</b></summary>

<br>

Serve **Python 3.11** o più recente.

```bash
python -m venv .venv
.venv\Scripts\pip install "pyside6-essentials==6.12.*" psutil
.venv\Scripts\python run.py
```

Su macOS e Linux: `.venv/bin/pip ...`, poi `.venv/bin/python run.py`.

Prove senza schermo: `python run.py --collaudo 12` (letture vere, riquadri, pannelli, stacco e rientro) e
`python run.py --foto fuori.png 300 1000` (fotografia della barra).
Pacchetto Windows: `installer\build.ps1`.

</details>

## 📜 Licenza

**tk-widget** è software libero: © 2026 Pietro De Filippis (TecnikGeek), licenza
**[GNU Affero General Public License v3.0](COPYING)** o successiva. Puoi usarlo, studiarlo, modificarlo e
condividerlo; è fornito **così com'è, senza alcuna garanzia**. I testi delle licenze dei componenti inclusi
(Qt/PySide6, psutil, Python) sono nella cartella [`licenze/`](licenze/) e nel programma, in *Informazioni → Licenze e codice
sorgente*.

> Il nome **tk-widget** e il logo non sono coperti dalla licenza (AGPL, sezione 7): una versione modificata deve
> avere un nome e un logo diversi.

---

<div align="center">

**Ti è utile?** Tutte le funzioni sono gratis per tutti. Se vuoi, un caffè aiuta a migliorarlo e a crearne altri.

<a href="https://pietrodefilippis.it/donazione/"><img alt="Offrimi un caffè" src="https://img.shields.io/badge/%E2%98%95%20%20Offrimi%20un%20caff%C3%A8-pietrodefilippis.it-f59e0b?style=for-the-badge"></a>

<sub>Creato da <a href="https://pietrodefilippis.it">Pietro De Filippis · TecnikGeek</a> — Webmaster & UX/UI Designer</sub>

</div>
