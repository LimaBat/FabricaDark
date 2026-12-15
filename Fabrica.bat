@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Fabrica Dark

rem ---- encontra o Python (prefere o launcher "py") ----
set "PY="
set "PYW="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3" && set "PYW=pyw -3"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python" && set "PYW=pythonw"
if not defined PY goto :sem_python

rem ---- "Fabrica.bat texto" abre o modo antigo, no cmd; "Fabrica.bat classica" abre a janela antiga ----
if /i "%~1"=="texto" goto :modo_texto
if /i "%~1"=="classica" (
  start "" %PYW% "%~dp0fabrica_classica.pyw"
  exit /b 0
)

rem ---- primeira vez: instala os componentes ----
%PY% -c "import PIL, edge_tts" >nul 2>nul
if errorlevel 1 goto :instalar

:abrir
rem abre a janela sem a tela preta (arrastar um .txt aqui gera so aquele roteiro)
start "" %PYW% "%~dp0fabrica_app.pyw" %*
exit /b 0

:instalar
echo.
echo  Preparando a Fabrica Dark - so na primeira vez, aguarde...
echo.
%PY% -m pip install --upgrade --disable-pip-version-check pillow edge-tts customtkinter
%PY% -c "import PIL, edge_tts" >nul 2>nul
if not errorlevel 1 goto :abrir
%PY% -m pip install --user --upgrade --disable-pip-version-check pillow edge-tts customtkinter
%PY% -c "import PIL, edge_tts" >nul 2>nul
if not errorlevel 1 goto :abrir
echo.
echo  [!] Nao consegui instalar os componentes. Verifique a internet e tente de novo.
echo.
pause
exit /b 1

:modo_texto
%PY% "%~dp0fabrica.py"
if "%errorlevel%"=="1" pause
exit /b 0

:sem_python
echo.
echo  [!] O Python nao foi encontrado neste computador.
echo.
echo      Jeito rapido: abra o PowerShell e rode:
echo          winget install -e --id Python.Python.3.12
echo.
echo      Ou baixe em https://www.python.org/downloads/
echo      e na instalacao MARQUE a caixa "Add python.exe to PATH".
echo.
echo      Depois feche esta janela e abra o Fabrica.bat de novo.
echo.
pause
exit /b 1
