@echo off
REM Abre o Idle Helper. Use pythonw (sem "w" = com janela preta de console):
REM o app tem interface propria e nao precisa de terminal atras dela.
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\pythonw.exe" (
  start "" ".venv\Scripts\pythonw.exe" run.py
  exit /b 0
)

REM Sem ambiente isolado: tenta o Python do sistema.
where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw run.py
  exit /b 0
)

echo.
echo  O ambiente do app nao foi encontrado.
echo  Rode INSTALAR.bat uma vez antes de usar este atalho.
echo.
pause
