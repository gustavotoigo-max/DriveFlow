@echo off
rem Uso: Compilar.bat [datarestore|nexotool]   (padrao: datarestore, a versao publicada neste repositorio)
rem Publicar: nao publique a mao; use Actions > Publicar no site Nexotool (publica as duas marcas, ver CLAUDE.md).
rem As duas versoes fazem exatamente o mesmo; muda so a identidade visual, a licenca (so Nexotool)
rem e o canal de atualizacao (Nexotool pelo site; Datarestore pelos releases deste repositorio).
cd /d "%~dp0"
setlocal
set MARCA=%~1
if "%MARCA%"=="" set MARCA=datarestore
if /i not "%MARCA%"=="datarestore" if /i not "%MARCA%"=="nexotool" echo ERRO: marca deve ser datarestore ou nexotool& exit /b 1
rem Nexotool: compilada com o Nuitka (codigo C compilado, mais dificil de burlar a licenca); so o instalador usa.
if /i "%MARCA%"=="nexotool" (
  ".venv\Scripts\python.exe" -m pip install -r requirements-monitoring.txt nuitka
  if errorlevel 1 exit /b 1
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\compilar_nexotool.ps1 -Python ".venv\Scripts\python.exe"
  if errorlevel 1 exit /b 1
  echo Versao Nexotool: dist\DriveFlow\DriveFlow.exe ^(gere o instalador com DriveFlow.iss /DMyAppMarca=nexotool^).
  pause
  exit /b 0
)
".venv\Scripts\python.exe" -m pip install -r requirements-monitoring.txt pyinstaller
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m marca_ui.definir_marca %MARCA%
if errorlevel 1 exit /b 1
if not exist "driveflow\oauth_client.json" echo AVISO: driveflow\oauth_client.json ausente. O executavel pedira o JSON OAuth ao conectar.
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m PyInstaller --noconfirm DriveFlow.spec
if errorlevel 1 exit /b 1
for /f "tokens=2 delims='" %%v in (driveflow\version.py) do set DRIVEFLOW_VERSION=%%v
if "%DRIVEFLOW_VERSION%"=="" echo ERRO: versao nao encontrada em driveflow\version.py& exit /b 1
rem Pacote da versao em pasta: anexo do release usado pelo atualizador das instalacoes em pasta.
powershell -NoProfile -Command "Compress-Archive -Path 'dist\DriveFlow\*' -DestinationPath 'dist\DriveFlow-v%DRIVEFLOW_VERSION%-pasta.zip' -Force"
if errorlevel 1 exit /b 1
set DRIVEFLOW_ONEFILE=1
".venv\Scripts\python.exe" -m PyInstaller --noconfirm DriveFlow.spec
if errorlevel 1 exit /b 1
echo Versao portatil: dist\DriveFlow-v*-portatil.exe. Copie somente esse executavel.
echo Versao em pasta: dist\DriveFlow\DriveFlow.exe (abre mais rapido; o instalador usa esta). Pacote: dist\DriveFlow-v*-pasta.zip.
pause
