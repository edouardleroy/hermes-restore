#!/usr/bin/env python3
"""
Hermes Complete Backup — backup AUTO-CONTENIDO para reinstalar desde cero.

Este script crea un backup que incluye TODO lo necesario para instalar
Hermes Agent en un Windows completamente limpio:

  ✔  Configuración (config.yaml, .env, state.db, auth.json)
  ✔  Skills, sesiones, cron, memorias
  ✔  Código fuente de Hermes Agent (hermes-agent/)
  ✔  uv.exe + uvx.exe (gestor de paquetes)
  ✔  hermes-restore.exe (restaurador autónomo)
  ✔  install.bat (script de instalación desde cero)
  ✔  Instrucciones (LEEME.txt)

Uso:
    python complete_backup.py                          # Backup completo
    python complete_backup.py -o D:\backup.zip         # Ruta personalizada
    python complete_backup.py --quick                  # Solo lo esencial
"""

import os
import sys
import zipfile
import argparse
from pathlib import Path
from datetime import datetime
import shutil
import subprocess

# ─── Configuración ───────────────────────────────────────────

HERMES_HOME = Path(os.environ.get("HERMES_HOME", Path.home() / "AppData" / "Local" / "hermes"))
HERMES_SOURCE = HERMES_HOME / "hermes-agent"  # Código fuente
BACKUP_DIR_DEFAULT = Path.home() / "hermes-backups"
RESTORER_EXE = Path.home() / "Desktop" / "hermes-restore.exe"
RESTORER_PY = Path.home() / "Desktop" / "hermes_restore.py"
INSTALL_BAT = Path(__file__).parent / "src" / "install.bat"
SCRIPT_SELF = Path(__file__)

# Lo que el backup NORMAL ya incluye (estado de Hermes)
ESSENTIAL_FILES = [
    "config.yaml", ".env", "state.db", "auth.json", "auth.lock",
    "channel_directory.json", "discord_threads.json",
    "gateway_state.json", "gateway.lock", "gateway.pid",
    "processes.json",
    "SOUL.md", ".hermes_history",
]

ESSENTIAL_DIRS = [
    "cron", "memories", "kanban",
]

# Directorios grandes que se excluyen del código fuente
EXCLUDE_DIRS = {
    "node_modules", ".git", "__pycache__",
    "venv", "build", "dist",
    ".github", "docs", "website", "web",
    "nix", "docker", "packaging",
    "tui_gateway", "ui-tui", "apps",
    "optional-mcps", "optional-skills",
    "datagen-config-examples", "infographic",
    "locales", "assets",
}

EXCLUDE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".ico",
                      ".woff", ".woff2", ".ttf", ".eot",
                      ".mp4", ".webm"}

# ─── Colores ─────────────────────────────────────────────────

class C:
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    CYAN = "\033[96m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

def cprint(color, text, end="\n"):
    if sys.platform == "win32" and not os.environ.get("TERM"):
        print(text, end=end)
    else:
        print(f"{color}{text}{C.RESET}", end=end)

# ─── Utilidades ZIP ──────────────────────────────────────────

def add_to_zip(zf, arcname, source_path):
    """Agrega un archivo al ZIP."""
    if not source_path.exists():
        return False
    zf.write(str(source_path), arcname)
    return True

def add_dir_to_zip(zf, arc_prefix, source_dir, exclude_dirs=None, exclude_exts=None):
    """Agrega un directorio recursivamente al ZIP."""
    if exclude_dirs is None:
        exclude_dirs = set()
    if exclude_exts is None:
        exclude_exts = set()

    count = 0
    skip_count = 0

    for root, dirs, files in os.walk(str(source_dir)):
        # Saltar directorios excluidos
        rel_root = Path(root).relative_to(source_dir)
        dirs[:] = [d for d in dirs if d not in exclude_dirs and
                   not any(part.startswith(".") for part in Path(rel_root, d).parts)]

        for f in files:
            ext = Path(f).suffix.lower()
            if ext in exclude_exts:
                skip_count += 1
                continue
            if f.endswith(".pyc"):
                skip_count += 1
                continue

            file_path = Path(root) / f
            arc_name = f"{arc_prefix}/{rel_root / f}" if str(rel_root) != "." else f"{arc_prefix}/{f}"

            try:
                zf.write(str(file_path), arc_name)
                count += 1
            except Exception:
                skip_count += 1

    return count, skip_count

# ─── Backup ──────────────────────────────────────────────────

def create_complete_backup(output_path, quick=False):
    """Crea un backup completo auto-contenido."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cprint(C.CYAN, f"\n{'='*60}")
    cprint(C.CYAN, f"📦  BACKUP COMPLETO — Hermes Agent")
    cprint(C.CYAN, f"{'='*60}\n")

    with zipfile.ZipFile(str(output_path), "w", zipfile.ZIP_DEFLATED) as zf:
        # ── 1. Archivos esenciales de configuración ──
        cprint(C.BOLD, "1/5  📋 Estado de Hermes...")
        count_config = 0
        for f in ESSENTIAL_FILES:
            fpath = HERMES_HOME / f
            if add_to_zip(zf, f, fpath):
                count_config += 1

        for d in ESSENTIAL_DIRS:
            dpath = HERMES_HOME / d
            if dpath.exists():
                c, s = add_dir_to_zip(zf, d, dpath)
                count_config += c

        # Skills (pero sin los bundled que pesan)
        skills_dir = HERMES_HOME / "skills"
        if skills_dir.exists():
            c, s = add_dir_to_zip(zf, "skills", skills_dir)
            count_config += c

        cprint(C.GREEN, f"     ✓ {count_config} archivos de configuración")

        # ── 2. Sessions y logs ──
        if not quick:
            for d in ["sessions", "logs"]:
                dpath = HERMES_HOME / d
                if dpath.exists():
                    c, s = add_dir_to_zip(zf, d, dpath)
                    cprint(C.GREEN, f"     ✓ {c} archivos en {d}/")

        # ── 3. Código fuente de Hermes ──
        cprint(C.BOLD, "\n2/5  📁 Código fuente de Hermes Agent...")

        if HERMES_SOURCE.exists():
            count_src, _ = add_dir_to_zip(
                zf, "hermes-agent", HERMES_SOURCE,
                exclude_dirs=EXCLUDE_DIRS,
                exclude_exts=EXCLUDE_EXTENSIONS
            )
            cprint(C.GREEN, f"     ✓ {count_src} archivos del código fuente")
        else:
            cprint(C.YELLOW, f"     ⚠️  No se encuentra el código fuente en {HERMES_SOURCE}")

        # ── 4. Binarios (uv) ──
        cprint(C.BOLD, "\n3/5  🔧 Binarios...")
        bins = ["uv.exe", "uvw.exe", "uvx.exe"]
        bcount = 0
        for b in bins:
            bpath = HERMES_HOME / "bin" / b
            if bpath.exists():
                zf.write(str(bpath), f"bin/{b}")
                bcount += 1
        # Also include the restore exe if available
        if RESTORER_EXE.exists():
            zf.write(str(RESTORER_EXE), "hermes-restore.exe")
            bcount += 1
            cprint(C.GREEN, f"     ✓ hermes-restore.exe incluido")
        if RESTORER_PY.exists():
            zf.write(str(RESTORER_PY), "hermes_restore.py")
            bcount += 1
            cprint(C.GREEN, f"     ✓ hermes_restore.py incluido")

        cprint(C.GREEN, f"     ✓ {bcount} binarios")

        # ── 5. Script de instalación ──
        cprint(C.BOLD, "\n4/5  📜 Script de instalación...")
        if INSTALL_BAT.exists():
            zf.write(str(INSTALL_BAT), "install.bat")
            cprint(C.GREEN, f"     ✓ install.bat incluido")
        else:
            # Fallback: buscar junto al script
            fallback = Path(__file__).resolve().parent / "src" / "install.bat"
            if fallback.exists():
                zf.write(str(fallback), "install.bat")
                cprint(C.GREEN, f"     ✓ install.bat incluido")

        # Crear README_INSTALL.txt
        readme_content = """╔══════════════════════════════════════════════════╗
║    🪄  HERMES AGENT — BACKUP COMPLETO        ║
║    Para instalar desde Windows desde cero     ║
╚══════════════════════════════════════════════════╝

¿QUÉ CONTIENE ESTE BACKUP?
──────────────────────────
  ✔  hermes-agent/    → Código fuente de Hermes Agent
  ✔  bin/uv.exe       → Gestor de paquetes uv
  ✔  config.yaml      → Tu configuración
  ✔  .env             → Tus credenciales
  ✔  state.db         → Tus sesiones e historial
  ✔  skills/          → Tus skills personalizados
  ✔  cron/            → Tus trabajos programados
  ✔  memories/        → Tus memorias
  ✔  install.bat      → Script de instalación automática
  ✔  LEEME.txt        → Este archivo

CÓMO INSTALAR DESDE CERO
─────────────────────────
  MÉTODO 1 — Automático (recomendado):
    1. Extrae este ZIP en cualquier carpeta
    2. Ejecuta install.bat (doble clic)
    3. El script instalará Python si es necesario,
       configurará Hermes, y restaurará tus datos

  MÉTODO 2 — Manual:
    1. Instala Python 3.11 desde python.org
    2. Extrae este ZIP
    3. Abre cmd en la carpeta extraída
    4. Ejecuta: install.bat

  MÉTODO 3 — Solo restaurar configuración:
    1. Si ya tienes Hermes instalado, usa:
       python hermes_restore.py backup.zip
       O
       hermes-restore.exe backup.zip

QUÉ HACE install.bat
─────────────────────
  1. Verifica/instala Python 3.11
  2. Restaura HERMES_HOME en %%LOCALAPPDATA%%\\hermes
  3. Restaura config.yaml, .env, state.db, auth.json
  4. Crea el venv e instala Hermes Agent
  5. Todo listo para usar

REQUISITOS
──────────
  • Windows 10 u 11
  • Conexión a internet (solo para bajar Python si no lo tienes)
  • 2 GB de espacio libre en disco

SOPORTE
───────
  Si algo sale mal: revisa el output del install.bat
  o restaura manualmente con hermes-restore.exe
"""
        zf.writestr("LEEME.txt", readme_content)
        cprint(C.GREEN, f"     ✓ LEEME.txt incluido")

        # ── Resumen ──
        total = 0
        for info in zf.infolist():
            if not info.filename.endswith("/"):
                total += 1

        size_mb = output_path.stat().st_size / (1024 * 1024)
        print()
        cprint(C.CYAN, f"{'='*60}")
        cprint(C.CYAN, f"✅  BACKUP COMPLETO: {output_path.name}")
        cprint(C.CYAN, f"   Tamaño: {size_mb:.1f} MB")
        cprint(C.CYAN, f"   Archivos: {total}")
        cprint(C.CYAN, f"{'='*60}")

    return True

# ─── Main ────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Hermes Complete Backup — backup auto-contenido para reinstalar desde cero"
    )
    parser.add_argument("-o", "--output", help="Ruta del archivo .zip de salida")
    parser.add_argument("--quick", action="store_true",
                        help="Modo rápido: solo configuración, skills y binarios (sin sessions/logs/código fuente)")

    args = parser.parse_args()

    # Banner
    banner = """
╔══════════════════════════════════════════════════╗
║     🪄  HERMES COMPLETE BACKUP  🪄              ║
║   Backup auto-contenido para reinstalar desde    ║
║   Windows desde cero                             ║
╚══════════════════════════════════════════════════╝
"""
    cprint(C.CYAN, banner)

    # Generar nombre
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    output = args.output or str(BACKUP_DIR_DEFAULT / f"hermes-full-auto-{ts}.zip")

    print(f"  📍 Destino: {output}")
    if args.quick:
        cprint(C.YELLOW, "  ⚡ Modo rápido: sin sessions/logs/código fuente")

    success = create_complete_backup(output, quick=args.quick)
    return 0 if success else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        cprint(C.YELLOW, "\n  ⏹️  Interrumpido.")
        sys.exit(130)