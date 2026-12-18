# Crea <dist>\tk-widget-<ver>-windows.zip (aggiornamento), <dist>\tk-widget-<ver>-portatile.zip
# e <dist>\tk-widget-setup-<ver>.exe (installazione). Modello: tk-desk / tk-iscrizioni.
# Venv: .venv del progetto se c'è, altrimenti $env:TKWIDGET_VENV (predefinito C:\dev\venv-tkwidget).
# Dist: $env:TKWIDGET_DIST (predefinito C:\dev\tk-widget-dist), fuori da Dropbox: i pacchetti pesano.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
$version = (Select-String -Path 'tkwidget\__init__.py' -Pattern 'VERSION = "(.+)"').Matches[0].Groups[1].Value
$stageRoot = Join-Path $env:TEMP 'tkwidget-stage'
$stage = Join-Path $stageRoot 'app'
$dist = if ($env:TKWIDGET_DIST) { $env:TKWIDGET_DIST } else { 'C:\dev\tk-widget-dist' }
$venv = if (Test-Path (Join-Path $root '.venv')) { Join-Path $root '.venv' } elseif ($env:TKWIDGET_VENV) { $env:TKWIDGET_VENV } else { 'C:\dev\venv-tkwidget' }

# Smart App Control blocca .venv\Scripts\python.exe (lanciatore non firmato): Python di base + librerie del venv
$venvPy = ((Get-Content (Join-Path $venv 'pyvenv.cfg') | Where-Object { $_ -match '^home\s*=' }) -replace '^home\s*=\s*', '').Trim() + '\python.exe'
function VenvPy { $env:PYTHONPATH = Join-Path $venv 'Lib\site-packages'; try { & $venvPy @args } finally { Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue } }
Write-Host "== tk-widget ${version} (venv $venv)"
if (Test-Path $stageRoot) { Remove-Item $stageRoot -Recurse -Force }
New-Item -ItemType Directory -Force $stage | Out-Null
New-Item -ItemType Directory -Force $dist | Out-Null

function Robo($src, $dst, [string[]]$extra) {
    & robocopy $src $dst /E /R:2 /W:2 /NFL /NDL /NJH /NJS /NP @extra | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy fallito ($LASTEXITCODE): $src" }
}

# icone
VenvPy tools\genera_icona.py | Out-Null
if (-not (Test-Path 'assets\tk-widget.ico')) { throw 'Icona non generata' }

# Python ridotto (senza tkinter, test, pip…) + solo le parti di Qt che servono
$homeLine = Get-Content "$venv\pyvenv.cfg" | Where-Object { $_ -match '^home\s*=' }
$pyHome = ($homeLine -replace '^home\s*=\s*', '').Trim()
$pyTarget = (Get-Item $pyHome).Target     # uv mette una giunzione: via SSH non si attraversa
if ($pyTarget) { $pyHome = @($pyTarget)[0] }
# Controllo intelligente delle app di Windows blocca i Python non firmati (es. quelli che scarica uv):
# nel pacchetto va solo il Python ufficiale di python.org, firmato dalla Python Software Foundation
$pyDll = Get-ChildItem $pyHome -File | Where-Object { $_.Name -match '^python3\d+\.dll$' } | Select-Object -First 1
if (-not $pyDll -or (Get-AuthenticodeSignature $pyDll.FullName).Status -ne 'Valid') {
    throw "Il Python del venv ($pyHome) non è firmato: Controllo intelligente delle app lo bloccherebbe. Rifai il venv con il Python ufficiale di python.org: uv venv --python 'C:\Program Files\Python313\python.exe' <venv>"
}
$py = Join-Path $stage 'python'
Robo $pyHome $py @('/XD', 'test', 'tests', 'idlelib', 'tkinter', 'turtledemo', 'tcl', 'include', 'libs', 'Scripts',
                   'ensurepip', 'lib2to3', 'site-packages', '__phello__', 'pydoc_data',
                   '/XF', '*.pdb', '_tkinter.pyd', 'tcl*.dll', 'tk*.dll', 'EXTERNALLY-MANAGED')
$sp = "$venv\Lib\site-packages"
$dsp = Join-Path $py 'Lib\site-packages'
New-Item -ItemType Directory -Force $dsp | Out-Null
foreach ($p in @('shiboken6', 'psutil')) {
    if (-not (Test-Path "$sp\$p")) { throw "Libreria mancante nel venv: $p" }
    Robo "$sp\$p" "$dsp\$p" @('/XD', '__pycache__', 'tests', 'testing')
}
$meta = @('shiboken6', 'pyside6', 'psutil')
Get-ChildItem $sp -Directory -Filter '*.dist-info' | Where-Object { $meta -contains (($_.Name -split '-')[0].ToLower()) } |
    ForEach-Object { Robo $_.FullName "$dsp\$($_.Name)" @() }

# PySide6: solo Core, Gui, Widgets e Network (QLocalServer: una copia sola del programma)
$ps = "$sp\PySide6"
$dps = "$dsp\PySide6"
New-Item -ItemType Directory -Force $dps | Out-Null
$files = @('pyside6.abi3.dll', 'QtCore.pyd', 'QtGui.pyd', 'QtWidgets.pyd', 'QtNetwork.pyd',
           'Qt6Core.dll', 'Qt6Gui.dll', 'Qt6Widgets.dll', 'Qt6Network.dll', 'Qt6Svg.dll')
Get-ChildItem $ps -File | Where-Object {
    $_.Extension -eq '.py' -or $files -contains $_.Name -or $_.Name -match '^(msvcp140|vcruntime140|concrt140)'
} | ForEach-Object { Copy-Item $_.FullName $dps }
foreach ($plug in @('platforms\qwindows.dll', 'platforms\qoffscreen.dll', 'styles\qmodernwindowsstyle.dll',
                    'iconengines\qsvgicon.dll', 'imageformats\qico.dll', 'imageformats\qjpeg.dll',
                    'imageformats\qsvg.dll')) {
    $srcp = Join-Path "$ps\plugins" $plug
    if (Test-Path $srcp) {
        $dstp = Join-Path "$dps\plugins" $plug
        New-Item -ItemType Directory -Force (Split-Path $dstp) | Out-Null
        Copy-Item $srcp $dstp
    }
}
New-Item -ItemType Directory -Force "$dps\translations" | Out-Null
foreach ($c in 'it', 'fr', 'es', 'ru', 'zh_CN') {  # testi delle finestre standard di Qt
    Copy-Item "$ps\translations\qtbase_$c.qm" "$dps\translations\" -ErrorAction Stop
}

Robo 'tkwidget' "$stage\tkwidget" @('/XD', '__pycache__')
Robo 'assets' "$stage\assets" @()
Copy-Item 'run.py' $stage

# licenze: AGPL di tk-widget + testi dei componenti inclusi
$env:PYTHONIOENCODING = 'utf-8'
VenvPy tools\genera_licenze.py "$stage\licenze"
if ($LASTEXITCODE -ne 0 -or -not (Test-Path "$stage\licenze\COPYING-AGPL-3.0.txt") -or -not (Test-Path "$stage\licenze\COMPONENTI.txt")) {
    throw 'Cartella licenze non creata'
}

& "$py\python.exe" -m compileall -q "$py\Lib" 2>$null | Out-Null
# il codice di tk-widget va nel pacchetto solo compilato
& "$py\python.exe" -m compileall -q -b "$stage\tkwidget" 2>$null | Out-Null
Get-ChildItem "$stage\tkwidget" -Recurse -File -Filter '*.py' | Remove-Item -Force
Get-ChildItem "$stage\tkwidget" -Recurse -Directory -Filter '__pycache__' | Remove-Item -Recurse -Force
if (Get-ChildItem "$stage\tkwidget" -Recurse -File -Filter '*.py') { throw 'Nel pacchetto sono rimasti dei sorgenti .py' }

# collaudo con il Python del pacchetto: letture vere, riquadri, pannelli, stacco e rientro
$env:QT_QPA_FONTDIR = "$env:WINDIR\Fonts"
$env:TKWIDGET_DATA = Join-Path $stageRoot 'dati-collaudo'
$ErrorActionPreference = 'Continue'
$out = & "$py\python.exe" "$stage\run.py" --collaudo 12 2>&1 | Out-String
$ErrorActionPreference = 'Stop'
Remove-Item Env:TKWIDGET_DATA
if ($out -notmatch 'COLLAUDO OK') { throw "Collaudo del pacchetto fallito:`n$out" }
Write-Host "   collaudo del pacchetto OK"
($out -split "`n") | Where-Object { $_ -match 'processore usato|riquadri|azioni' } | ForEach-Object { Write-Host "   $($_.Trim())" }

# fotografia della barra fatta dal pacchetto: se la grafica non si disegna, si vede subito
$shot = Join-Path $dist "anteprima-$version.png"
& "$py\pythonw.exe" "$stage\run.py" --foto "$shot" 300 1000 | Out-Null
if (-not (Test-Path $shot)) { throw 'Il pacchetto non riesce a disegnare la barra' }
Remove-Item "$py\python.exe"

Get-ChildItem $stage -Recurse -Directory -Filter 'Dati' | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

$zipCode = "import os,sys,zipfile`nsrc,dst=sys.argv[1],sys.argv[2]`nwith zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:`n  for d,_,fs in os.walk(src):`n    for f in fs:`n      p=os.path.join(d,f); z.write(p, os.path.relpath(p,src).replace(os.sep,'/'))"
$updateZip = Join-Path $dist "tk-widget-$version-windows.zip"
& "$pyHome\python.exe" -c $zipCode $stage $updateZip
if ($LASTEXITCODE -ne 0) { throw 'ZIP aggiornamento fallito' }
$checkCode = "import sys,zipfile`nn=set(zipfile.ZipFile(sys.argv[1]).namelist())`nm=[x for x in ('licenze/COPYING-AGPL-3.0.txt','licenze/COMPONENTI.txt','tkwidget/tk_licenza.pyc','tkwidget/tk_aggiornamento.pyc','assets/tk-widget.ico','python/pythonw.exe','run.py') if x not in n]`nprint('mancano: '+', '.join(m) if m else 'ok')`nsys.exit(1 if m else 0)"
$check = & "$pyHome\python.exe" -c $checkCode $updateZip
if ($LASTEXITCODE -ne 0) { throw "ZIP incompleto: $check" }
Write-Host "   ZIP con licenze, librerie comuni e icona: $check"

# versione portatile: cartella da estrarre con «Avvia tk-widget.cmd»
$pack = Join-Path $stageRoot "pack\tk-widget-$version"
New-Item -ItemType Directory -Force "$pack\Dati" | Out-Null
Set-Content -Path "$pack\Dati\.tieni" -Value '' -Encoding ASCII
Robo $stage "$pack\app" @()
foreach ($nome in @('Avvia tk-widget.cmd', 'Installa tk-widget.cmd')) {
    $cmd = Get-Content "$PSScriptRoot\$nome" -Raw
    [IO.File]::WriteAllText("$pack\$nome", ($cmd -replace "`r?`n", "`r`n"), [Text.Encoding]::ASCII)
}
$readme = Get-Content "$PSScriptRoot\Leggimi.txt" -Raw -Encoding UTF8
[IO.File]::WriteAllText("$pack\Leggimi.txt", ($readme -replace "`r?`n", "`r`n"), (New-Object Text.UTF8Encoding($true)))
$portZip = Join-Path $dist "tk-widget-$version-portatile.zip"
& "$pyHome\python.exe" -c $zipCode (Join-Path $stageRoot 'pack') $portZip
if ($LASTEXITCODE -ne 0) { throw 'ZIP portatile fallito' }

$sizeKb = [int]((Get-ChildItem $stage -Recurse -File | Measure-Object Length -Sum).Sum / 1KB)
$map = [ordered]@{
    NAME = 'tk-widget'
    SLUG = 'tk-widget'
    TAGLINE = 'i riquadri del tuo computer'
    SUBDIR = 'app'
    DATADIR = 'Dati'
    ICON = 'tk-widget.ico'
    ACCENT = '#8b5cf6'
    UNINSTALL = 'cmd'
    UNINSTALLKEY = 'tk-widget'
    LNK = 'tk-widget'
    LEGACYLNK = ''
    LAUNCHSCHEMA = ''
    ITEMS = ''
    VERSION = $version
    SIZEKB = "$sizeKb"
}
# --- ZIP di installazione: niente setup.exe, Controllo intelligente delle app di Windows lo blocca (exe nuovo e non
#     firmato). Installa tk_installa.py col pythonw.exe del pacchetto, firmato. Impostazioni prese da $map.
$cfgInstalla = @{ versione = $version; nome = $map.NAME; slug = $map.SLUG; motto = [string]$map.TAGLINE; accento = $map.ACCENT
    icona = $map.ICON; dati = $map.DATADIR; collegamento = $map.LNK; collegamento_vecchio = $map.LEGACYLNK; chiave = $map.UNINSTALLKEY }
foreach ($k in @{ REGKEYS = 'chiavi_registro'; REGAPPS = 'app_registrate'; EXTRADATA = 'dati_extra' }.GetEnumerator()) {
    if ($map.Contains($k.Key) -and $map[$k.Key]) { $cfgInstalla[$k.Value] = @(([string]$map[$k.Key]).Split(';') | Where-Object { $_ }) }
}
$installZip = & "$env:USERPROFILE\Dropbox\CLAUDE\tk-software\librerie\tk_zip_installa.ps1" -Stage $stage -Dist $dist -PyHome $pyHome -Cfg $cfgInstalla

$sha = (Get-FileHash $updateZip -Algorithm SHA256).Hash.ToLower()
Write-Host "== Creati:"
Write-Host "   $installZip ($([math]::Round((Get-Item $installZip).Length/1MB,1)) MB)"
Write-Host "   $portZip ($([math]::Round((Get-Item $portZip).Length/1MB,1)) MB)"
Write-Host "   $updateZip"
Write-Host "   sha256 aggiornamento: $sha"
Remove-Item $stageRoot -Recurse -Force
