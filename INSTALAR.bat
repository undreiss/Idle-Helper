@echo off
REM ---------------------------------------------------------------------------
REM  Idle Helper Desktop — instalador para Windows
REM
REM  Cria um ambiente Python isolado dentro da pasta do app (.venv), instala as
REM  dependencias nele e deixa um atalho na area de trabalho.
REM
REM  O ambiente e isolado de proposito: nada do que este instalador faz mexe no
REM  Python do sistema nem nos pacotes de outros programas. Pra desinstalar,
REM  apague a pasta do app e o atalho.
REM ---------------------------------------------------------------------------
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo  ============================================
echo   Idle Helper Desktop — instalacao
echo  ============================================
echo.

REM --- 1. Python instalado? --------------------------------------------------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)

if not defined PY (
  echo  [X] Python nao encontrado nesta maquina.
  echo.
  echo      Baixe em https://www.python.org/downloads/windows/
  echo      IMPORTANTE: marque "Add python.exe to PATH" na primeira tela,
  echo      e mantenha marcado "tcl/tk and IDLE" ^(a janela do app usa Tkinter^).
  echo.
  echo      Depois de instalar, rode este arquivo de novo.
  echo.
  pause
  exit /b 1
)

echo  [1/4] Python encontrado.
%PY% --version

REM --- 2. Tkinter presente? --------------------------------------------------
%PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 (
  echo.
  echo  [X] Este Python foi instalado sem Tkinter, e a janela do app depende dele.
  echo      Reinstale o Python marcando a opcao "tcl/tk and IDLE".
  echo.
  pause
  exit /b 1
)

REM --- 3. Ambiente isolado + dependencias ------------------------------------
echo.
echo  [2/4] Preparando o ambiente ^(.venv^)...
if not exist ".venv\Scripts\python.exe" (
  %PY% -m venv .venv
  if errorlevel 1 (
    echo  [X] Falha ao criar o ambiente virtual.
    pause
    exit /b 1
  )
)

echo.
echo  [3/4] Instalando dependencias ^(pode demorar alguns minutos^)...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo  [X] Falha ao instalar as dependencias. Confira sua conexao e tente de novo.
  pause
  exit /b 1
)

REM --- 4. Atalho na area de trabalho -----------------------------------------
echo.
echo  [4/4] Criando atalho na area de trabalho...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$s=(New-Object -ComObject WScript.Shell); ^
   $l=$s.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Idle Helper.lnk'); ^
   $l.TargetPath='%CD%\IdleHelper.bat'; ^
   $l.WorkingDirectory='%CD%'; ^
   $l.IconLocation='%CD%\.venv\Scripts\pythonw.exe,0'; ^
   $l.Description='Idle Helper Desktop'; ^
   $l.Save()" >nul 2>nul

echo.
echo  ============================================
echo   Pronto!
echo  ============================================
echo.
echo   Abra pelo atalho "Idle Helper" na area de trabalho,
echo   ou pelo arquivo IdleHelper.bat aqui nesta pasta.
echo.
echo   O Google Chrome precisa estar instalado — o app abre
echo   uma janela dele pra jogar.
echo.
pause
