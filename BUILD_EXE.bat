@echo off
REM ---------------------------------------------------------------------------
REM  Gera dist\IdleHelper.exe — um arquivo unico, sem Python na maquina de quem
REM  recebe. Isto e pra QUEM PUBLICA o app, nao pra quem usa.
REM
REM  Quem usa tem dois caminhos:
REM    - baixar o IdleHelper.exe pronto (nao precisa de nada instalado), ou
REM    - rodar INSTALAR.bat (precisa de Python).
REM ---------------------------------------------------------------------------
setlocal
chcp 65001 >nul
cd /d "%~dp0"

set "PY=python"
where py >nul 2>nul && set "PY=py -3"

echo.
echo  Instalando/atualizando o PyInstaller...
%PY% -m pip install --upgrade pyinstaller
if errorlevel 1 (
  echo  [X] Nao foi possivel instalar o PyInstaller.
  pause
  exit /b 1
)

echo.
echo  Limpando builds anteriores...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

echo.
echo  Compilando ^(demora alguns minutos^)...
%PY% -m PyInstaller idlehelper.spec --noconfirm
if errorlevel 1 (
  echo.
  echo  [X] Falha na compilacao.
  pause
  exit /b 1
)

echo.
echo  ============================================
echo   Pronto: dist\IdleHelper.exe
echo  ============================================
pause
