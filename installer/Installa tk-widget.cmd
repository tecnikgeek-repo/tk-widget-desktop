@echo off
rem Installa tk-widget per l'utente corrente: copia il programma, lo mette nel menu Start e lo avvia
rem con il computer. Nessun permesso di amministratore e nessun eseguibile nuovo (Windows 11 con il
rem Controllo intelligente delle app bloccherebbe un setup.exe non firmato).
start "" "%~dp0app\python\pythonw.exe" "%~dp0app\run.py" --installa
