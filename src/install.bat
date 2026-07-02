@echo off
title Hermes Installer — Instalación desde backup
chcp 65001 >nul

echo ╔══════════════════════════════════════════════════╗
echo ║     🪄  HERMES AGENT — INSTALADOR AUTÓNOMO      ║
echo ║   Instala Hermes desde cero usando solo el       ║
echo ║   contenido de este backup                       ║
echo ╚══════════════════════════════════════════════════╝
echo.

set "HERMES_SOURCE=%~dp0hermes-agent"
set "HERMES_TARGET=%LOCALAPPDATA%\hermes"
set "BACKUP_DIR=%~dp0"

:: ─── Detectar Python ───────────────────────────────────────
echo [1/5] Verificando Python...
where python >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo   ⚠️  Python no encontrado. Descargando Python 3.11...
    where curl >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        curl -L -o "%TEMP%\python-3.11.9-amd64.exe" https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe
        echo   Instalando Python 3.11...
        start /wait "%TEMP%\python-3.11.9-amd64.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0
        echo   ✅ Python instalado.
    ) else (
        echo   ❌ No se encontró curl. Descarga Python 3.11 manualmente desde:
        echo      https://www.python.org/downloads/release/python-3119/
        echo   y vuelve a ejecutar este script.
        pause
        exit /b 1
    )
) else (
    for /f "tokens=2 del==" %%i in ('python --version 2^>^&1') do set "PYVER=%%i"
    echo   ✅ Python %PYVER% detectado
)

:: ─── Verificar código fuente ──────────────────────────────
echo.
echo [2/5] Verificando código fuente de Hermes...
if not exist "%HERMES_SOURCE%\pyproject.toml" (
    echo   ❌ No se encuentra el código de Hermes en:
    echo      %HERMES_SOURCE%
    echo.
    echo   Asegúrate de que la carpeta 'hermes-agent' está junto a este script.
    pause
    exit /b 1
)
echo   ✅ Código fuente encontrado

:: ─── Crear HERMES_HOME ────────────────────────────────────
echo.
echo [3/5] Creando directorio Hermes...
if not exist "%HERMES_TARGET%" (
    mkdir "%HERMES_TARGET%"
    echo   ✅ Directorio creado: %HERMES_TARGET%
) else (
    echo   ⚠️  El directorio ya existe. Se omitirá si hay conflictos.
)

:: ─── Restaurar configuración desde backup ─────────────────
echo.
echo [4/5] Restaurando configuración...

:: Extraer config.yaml, .env, state.db, auth.json del backup ZIP
for %%z in ("%BACKUP_DIR%hermes-full-*.zip") do (
    if exist "%%z" (
        echo   Extrayendo archivos esenciales de %%~nxz...
        
        :: Buscar python o uv para extraer
        if exist "%HERMES_TARGET%\bin\uv.exe" (
            "%HERMES_TARGET%\bin\uv.exe" run python -c "
import zipfile, sys
z = zipfile.ZipFile(sys.argv[1])
essential = ['config.yaml', '.env', 'state.db', 'auth.json']
for f in essential:
    if f in z.namelist():
        data = z.read(f)
        with open(r'%HERMES_TARGET%\\' + f, 'wb') as out:
            out.write(data)
        print(f'  ✓ {f} restaurado')
z.close()
" "%%z"
        ) else (
            :: Fallback: python del sistema
            python -c "
import zipfile, sys
z = zipfile.ZipFile(sys.argv[1])
essential = ['config.yaml', '.env', 'state.db', 'auth.json']
for f in essential:
    if f in z.namelist():
        data = z.read(f)
        with open(sys.argv[2] + '\\\\' + f, 'wb') as out:
            out.write(data)
        print(f'  ✓ {f} restaurado')
z.close()
" "%%z" "%HERMES_TARGET%"
        )
    ) else (
        echo   ⚠️  No se encontró ningún backup .zip. Puedes restaurar manualmente después.
    )
    goto :extracted
)
:extracted

:: ─── Instalar Hermes ──────────────────────────────────────
echo.
echo [5/5] Instalando Hermes Agent...

:: Usar uv del backup si existe, si no usar pip
if exist "%HERMES_TARGET%\bin\uv.exe" (
    echo   Usando uv del backup...
    
    :: Crear venv
    if not exist "%HERMES_TARGET%\hermes-agent\venv" (
        echo   Creando entorno virtual...
        "%HERMES_TARGET%\bin\uv.exe" venv "%HERMES_TARGET%\hermes-agent\venv" --python 3.11
    )
    
    :: Instalar Hermes
    echo   Instalando dependencias e Hermes...
    cd /d "%HERMES_SOURCE%"
    "%HERMES_TARGET%\bin\uv.exe" pip install --python "%HERMES_TARGET%\hermes-agent\venv\Scripts\python.exe" -e . 2>&1
    if %ERRORLEVEL% NEQ 0 (
        echo   ⚠️  uv falló, intentando con pip...
        "%HERMES_TARGET%\hermes-agent\venv\Scripts\python.exe" -m pip install -e . 2>&1
    )
) else (
    echo   Usando pip del sistema...
    python -m venv "%HERMES_TARGET%\hermes-agent\venv"
    cd /d "%HERMES_SOURCE%"
    "%HERMES_TARGET%\hermes-agent\venv\Scripts\python.exe" -m pip install -e . 2>&1
)

:: ─── Verificar instalación ──────────────────────────────
echo.
echo ─────────────────────────────────────────────
"%HERMES_TARGET%\hermes-agent\venv\Scripts\hermes.exe" --version 2>&1
if %ERRORLEVEL% EQU 0 (
    echo.
    echo ✅  INSTALACIÓN COMPLETA
    echo.
    echo   Hermes Agent está instalado en:
    echo     %HERMES_TARGET%
    echo.
    echo   Para ejecutar Hermes:
    echo     %HERMES_TARGET%\hermes-agent\venv\Scripts\hermes.exe
    echo.
    echo   O añádelo al PATH:
    echo     set PATH=%%PATH%%;%HERMES_TARGET%\hermes-agent\venv\Scripts
    echo.
) else (
    echo.
    echo ❌  ERROR: Hermes no se instaló correctamente.
    echo     Revisa los mensajes de error arriba.
    echo.
)

echo.
echo Presiona cualquier tecla para salir...
pause >nul