@echo off
rem Avvia tk-widget (nessuna installazione). Le impostazioni stanno nella cartella "Dati".
start "" "%~dp0app\python\pythonw.exe" "%~dp0app\run.py" %*
