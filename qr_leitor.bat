@echo off
setlocal
REM Gera dist\qr_leitor.exe (arquivo unico, sem janela de console).
REM Usa o .venv do projeto se existir; senao, o python do PATH.

cd /d "%~dp0"

set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

"%PY%" --version >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python nao encontrado. Instale o Python ou crie o .venv.
    goto :fim
)

echo === Instalando dependencias ===
"%PY%" -m pip install --upgrade -r requirements.txt pyinstaller
if errorlevel 1 (
    echo [ERRO] Falha ao instalar as dependencias.
    goto :fim
)

echo.
echo === Gerando o executavel ===
"%PY%" -m PyInstaller --onefile --noconsole --clean --noconfirm ^
    --name qr_leitor ^
    qr_leitor.py
if errorlevel 1 (
    echo [ERRO] O PyInstaller falhou. Veja as mensagens acima.
    goto :fim
)

echo.
echo Pronto: %~dp0dist\qr_leitor.exe

:fim
echo.
pause
endlocal
