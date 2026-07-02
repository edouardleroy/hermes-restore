#!/usr/bin/env python3
"""
Hermes Backup Restorer — Aplicación independiente para restaurar backups de Hermes Agent.
No requiere Hermes CLI ni Python especial. Funciona con Python estándar.

USO:
    python hermes_restore.py                      # Interactivo — te pregunta todo
    python hermes_restore.py backup.zip            # Restaura al HERMES_HOME detectado
    python hermes_restore.py backup.zip -o D:\hermes  # Restaura a una ruta personalizada
    python hermes_restore.py backup.zip --dry-run  # Solo muestra qué se restaurará
    python hermes_restore.py --list backup.zip     # Inspecciona contenido del backup
"""

import os
import sys
import shutil
import zipfile
import argparse
from pathlib import Path
from datetime import datetime
import textwrap


# ─── Detectar HERMES_HOME ───────────────────────────────────────────────────────

def detect_hermes_home():
    """Detecta el directorio HERMES_HOME automáticamente (Windows primero)."""
    # 1. Variable de entorno
    env_home = os.environ.get("HERMES_HOME")
    if env_home and Path(env_home).exists():
        return Path(env_home)

    # 2. Windows: %LOCALAPPDATA%\hermes
    if sys.platform == "win32":
        local_appdata = os.environ.get("LOCALAPPDATA")
        if local_appdata:
            candidate = Path(local_appdata) / "hermes"
            if candidate.exists():
                return candidate

    # 3. Unix: ~/.hermes
    unix_home = Path.home() / ".hermes"
    if unix_home.exists():
        return unix_home

    # 4. No encontrado — preguntar
    return None


# ─── Colores para terminal ────────────────────────────────────────────────────

class Colors:
    GREEN = "\033[92m" if sys.platform != "win32" or os.environ.get("TERM") else ""
    YELLOW = "\033[93m" if sys.platform != "win32" or os.environ.get("TERM") else ""
    RED = "\033[91m" if sys.platform != "win32" or os.environ.get("TERM") else ""
    CYAN = "\033[96m" if sys.platform != "win32" or os.environ.get("TERM") else ""
    BOLD = "\033[1m" if sys.platform != "win32" or os.environ.get("TERM") else ""
    RESET = "\033[0m" if sys.platform != "win32" or os.environ.get("TERM") else ""


def cprint(color, text, **kwargs):
    print(f"{color}{text}{Colors.RESET}", **kwargs)


# ─── Lógica principal ──────────────────────────────────────────────────────────

def list_backup(path: Path):
    """Muestra el contenido del backup."""
    if not path.exists():
        cprint(Colors.RED, f"✗ ERROR: No se encuentra el archivo: {path}")
        return False

    try:
        z = zipfile.ZipFile(str(path))
    except zipfile.BadZipFile:
        cprint(Colors.RED, f"✗ ERROR: '{path}' no es un archivo ZIP válido.")
        return False

    size_mb = path.stat().st_size / (1024 * 1024)
    cprint(Colors.CYAN, f"\n{'='*60}")
    cprint(Colors.CYAN, f"📦  BACKUP: {path.name}")
    cprint(Colors.CYAN, f"   Tamaño: {size_mb:.1f} MB")
    cprint(Colors.CYAN, f"   Modificado: {datetime.fromtimestamp(path.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')}")
    cprint(Colors.CYAN, f"{'='*60}\n")

    # Categorizar archivos
    categories = {
        "⚙️  Config": [],
        "🔐 Auth & Secrets": [],
        "🗄️  Base de datos": [],
        "🧠 Skills": [],
        "📝 Sesiones": [],
        "📋 Logs": [],
        "📂 Cron": [],
        "📁 Memorias": [],
        "📦 Binarios": [],
        "📄 Otros": [],
    }

    for info in z.infolist():
        if info.file_size == 0 and not info.filename.endswith("/"):
            continue
        fname = info.filename

        if fname == "config.yaml" or fname.startswith("config.yaml.bak"):
            categories["⚙️  Config"].append(fname)
        elif fname in (".env", "auth.json", "auth.lock"):
            categories["🔐 Auth & Secrets"].append(fname)
        elif fname == "state.db":
            categories["🗄️  Base de datos"].append(fname)
        elif fname.startswith("skills/"):
            categories["🧠 Skills"].append(fname)
        elif fname.startswith("sessions/"):
            categories["📝 Sesiones"].append(fname)
        elif fname.startswith("logs/"):
            categories["📋 Logs"].append(fname)
        elif fname.startswith("cron/"):
            categories["📂 Cron"].append(fname)
        elif fname.startswith("memories/"):
            categories["📁 Memorias"].append(fname)
        elif fname.startswith("bin/"):
            categories["📦 Binarios"].append(fname)
        else:
            categories["📄 Otros"].append(fname)

    total_items = 0
    for cat, items in categories.items():
        if items:
            size_str = ""
            if len(items) > 1:
                total_size = sum(z.getinfo(n).file_size for n in items)
                size_str = f" ({total_size/1024:.0f} KB)"
            cprint(Colors.YELLOW, f"  {cat}: {len(items)} archivo(s){size_str}")
            if len(items) <= 5:
                for item in items:
                    info = z.getinfo(item)
                    sz = info.file_size
                    sz_str = f"{sz/1024:.0f} KB" if sz > 1024 else f"{sz} B"
                    print(f"     └─ {item} ({sz_str})")
            else:
                # Mostrar solo los primeros 3 y contar el resto
                for item in items[:3]:
                    info = z.getinfo(item)
                    sz = info.file_size
                    sz_str = f"{sz/1024:.0f} KB" if sz > 1024 else f"{sz} B"
                    print(f"     └─ {item} ({sz_str})")
                print(f"     └─ ... y {len(items)-3} más")
            total_items += len(items)

    cprint(Colors.CYAN, f"\n  📊 Total: {total_items} archivos\n")
    z.close()
    return True


def verify_backup(path: Path) -> bool:
    """Verifica que el backup sea válido y tenga archivos esenciales."""
    try:
        z = zipfile.ZipFile(str(path))
    except zipfile.BadZipFile:
        return False

    names = z.namelist()
    essential = ["config.yaml", ".env", "state.db"]
    missing = [e for e in essential if e not in names]

    z.close()
    return len(missing) < 3  # Al menos debe tener algo esencial


def restore_backup(backup_path: Path, dest: Path, dry_run: bool = False, force: bool = False):
    """Restaura un backup de Hermes."""
    if not backup_path.exists():
        cprint(Colors.RED, f"✗ ERROR: No se encuentra el archivo: {backup_path}")
        return False

    if not verify_backup(backup_path):
        cprint(Colors.RED, "✗ ERROR: El backup parece inválido o corrupto.")
        return False

    size_mb = backup_path.stat().st_size / (1024 * 1024)
    cprint(Colors.CYAN, f"\n{'='*60}")
    cprint(Colors.CYAN, f"🔁  RESTAURANDO BACKUP")
    cprint(Colors.CYAN, f"   Origen:  {backup_path.name} ({size_mb:.1f} MB)")
    cprint(Colors.CYAN, f"   Destino: {dest}")
    cprint(Colors.CYAN, f"{'='*60}\n")

    # Verificar que el destino existe
    if not dest.exists():
        if dry_run:
            cprint(Colors.YELLOW, f"   [DRY-RUN] Se crearía el directorio: {dest}")
        else:
            dest.mkdir(parents=True, exist_ok=True)
            cprint(Colors.GREEN, f"✓ Directorio creado: {dest}")

    # Archivos que causarían conflicto
    conflict_files = ["config.yaml", ".env", "state.db", "auth.json"]
    existing_conflicts = [f for f in conflict_files if (dest / f).exists()]

    if existing_conflicts and not force and not dry_run:
        cprint(Colors.YELLOW, "\n⚠️  SE ENCONTRARON ARCHIVOS EXISTENTES:")
        for f in existing_conflicts:
            fpath = dest / f
            size = fpath.stat().st_size
            modified = datetime.fromtimestamp(fpath.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            print(f"     └─ {f} ({size/1024:.0f} KB, modificado {modified})")
        print()
        respuesta = input("  ¿Sobrescribir? (s/N): ").strip().lower()
        if respuesta != "s":
            cprint(Colors.YELLOW, "  Restauración cancelada.")
            return False

    # Extraer
    try:
        z = zipfile.ZipFile(str(backup_path))
        total = len(z.infolist())

        if dry_run:
            cprint(Colors.YELLOW, f"\n  [DRY-RUN] Modo simulación — no se escribirá nada.")
            cprint(Colors.YELLOW, f"  [DRY-RUN] Se extraerían {total} archivos a {dest}")
            # Mostrar estructura
            dirs = set()
            for info in z.infolist():
                if info.file_size == 0:
                    continue
                parent = str(Path(info.filename).parent)
                if parent and parent != ".":
                    dirs.add(parent)

            for d in sorted(dirs):
                print(f"     └─ {d}/")
            print(f"\n  Total: {total} archivos en {len(dirs)} carpetas")
            z.close()
            return True

        # Extraer
        extracted = 0
        errors = 0
        for i, info in enumerate(z.infolist()):
            if info.filename.endswith("/"):
                continue
            if info.file_size == 0:
                continue

            try:
                z.extract(info, str(dest))
                extracted += 1
            except Exception as e:
                cprint(Colors.RED, f"  ✗ Error extrayendo {info.filename}: {e}")
                errors += 1

            # Barra de progreso simple
            if total > 10 and (i % max(1, total // 20) == 0 or i == total - 1):
                pct = (i + 1) * 100 // total
                bar_len = 30
                filled = bar_len * (i + 1) // total
                bar = "█" * filled + "░" * (bar_len - filled)
                print(f"\r  [{bar}] {pct}% ({i+1}/{total})", end="", flush=True)

        z.close()
        print()  # Nueva línea después de la barra de progreso

        if errors > 0:
            cprint(Colors.RED, f"\n  ⚠️  {errors} error(es) durante la extracción.")
        else:
            cprint(Colors.GREEN, f"\n✓  Extraídos {extracted} archivos correctamente.")

        # Post-restauración: advertencias
        print()
        cprint(Colors.YELLOW, "📋  NOTAS POST-RESTAURACIÓN:")
        print("  • Si Hermes Agent está corriendo, reinícialo para que los cambios tomen efecto.")
        print("  • Si restauraste .env, verifica que las credenciales sigan siendo válidas.")
        print("  • state.db contiene el historial de sesiones — se usará automáticamente.")
        print()

        return True

    except Exception as e:
        cprint(Colors.RED, f"\n✗ ERROR FATAL: {e}")
        return False


# ─── Banner ─────────────────────────────────────────────────────────────────────

def show_banner():
    banner = r"""
╔══════════════════════════════════════════════════╗
║        🪄  HERMES BACKUP RESTORER  🪄          ║
║      Restaura tu agente sin necesidad de         ║
║      tener Hermes Agent instalado                ║
╚══════════════════════════════════════════════════╝
"""
    cprint(Colors.CYAN, banner)


# ─── MAIN ────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Hermes Backup Restorer — Restaura backups de Hermes Agent sin necesidad del CLI.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            EJEMPLOS:
              python hermes_restore.py                         # Modo interactivo
              python hermes_restore.py backup.zip              # Restaura al directorio detectado
              python hermes_restore.py backup.zip -o D:\\hermes  # Ruta personalizada
              python hermes_restore.py backup.zip --dry-run    # Simulación
              python hermes_restore.py --list backup.zip       # Inspeccionar backup
        """)
    )
    parser.add_argument("backup", nargs="?", help="Ruta al archivo .zip del backup")
    parser.add_argument("-o", "--output", help="Directorio de destino (default: detecta HERMES_HOME automáticamente)")
    parser.add_argument("--dry-run", action="store_true", help="Modo simulación — muestra qué se restauraría")
    parser.add_argument("--force", "-f", action="store_true", help="Sobrescribir sin preguntar")
    parser.add_argument("--list", "-l", action="store_true", help="Listar contenido del backup")

    args = parser.parse_args()

    show_banner()

    # ── Modo listar contenido ──
    if args.list:
        if not args.backup:
            cprint(Colors.RED, "✗ Debes especificar un archivo de backup con --list")
            return 1
        list_backup(Path(args.backup))
        return 0

    # ── Modo interactivo (sin argumentos) ──
    if not args.backup:
        cprint(Colors.BOLD, "🔍  MODO INTERACTIVO\n")

        # Buscar backups automáticamente
        backup_dirs = [
            Path.home() / "hermes-backups",
            Path.home() / "Desktop",
            Path.home() / "Downloads",
        ]
        found_backups = []
        for d in backup_dirs:
            if d.exists():
                found_backups.extend(sorted(d.glob("hermes-full-*.zip")))

        if found_backups:
            cprint(Colors.GREEN, "  📦 Backups encontrados:")
            for i, bp in enumerate(found_backups, 1):
                size = bp.stat().st_size / (1024 * 1024)
                print(f"     [{i}] {bp.name} ({size:.1f} MB) — {bp.parent}")
            print()
            choice = input("  Selecciona un backup (número) o escribe la ruta manualmente: ").strip()
            if choice.isdigit() and 1 <= int(choice) <= len(found_backups):
                args.backup = str(found_backups[int(choice) - 1])
            elif choice:
                args.backup = choice
            else:
                cprint(Colors.RED, "  ✗ Operación cancelada.")
                return 1
        else:
            cprint(Colors.YELLOW, "  No se encontraron backups automáticos.")
            ruta = input("  Introduce la ruta al archivo .zip del backup: ").strip()
            if not ruta:
                cprint(Colors.RED, "  ✗ Operación cancelada.")
                return 1
            args.backup = ruta

    backup_path = Path(args.backup).expanduser().resolve()

    # Validar backup
    if not backup_path.exists():
        cprint(Colors.RED, f"\n✗ ERROR: No se encuentra el archivo: {backup_path}")
        return 1

    if not backup_path.suffix.lower() == ".zip":
        cprint(Colors.RED, f"\n✗ ERROR: El archivo debe ser .zip, no '{backup_path.suffix}'")
        return 1

    cprint(Colors.GREEN, f"\n✓ Backup encontrado: {backup_path}\n")

    # Mostrar contenido (resumen)
    if not args.force:
        list_backup(backup_path)

    # ── Determinar destino ──
    if args.output:
        dest = Path(args.output).expanduser().resolve()
    else:
        detected = detect_hermes_home()
        if detected:
            dest = detected
            cprint(Colors.GREEN, f"✓ HERMES_HOME detectado: {dest}")
        else:
            cprint(Colors.YELLOW, "⚠️  No se pudo detectar HERMES_HOME automáticamente.")
            ruta = input("  Introduce el directorio de destino: ").strip()
            if not ruta:
                cprint(Colors.RED, "  ✗ Operación cancelada.")
                return 1
            dest = Path(ruta).expanduser().resolve()

    # ── ¿Es un backup de Hermes (archivos relativos) o una carpeta directa? ──
    # El backup de Hermes tiene archivos relativos a la raíz (config.yaml, .env, etc.)
    # Si el zip contiene una sola carpeta raíz, extraemos desde ahí
    z = zipfile.ZipFile(str(backup_path))
    names = z.namelist()
    z.close()

    has_dot_hermes_root = any(n.startswith(".hermes/") for n in names)
    has_hermes_root = any(n.startswith("hermes/") for n in names)
    has_config_root = "config.yaml" in names

    if has_dot_hermes_root:
        # Backup empaquetado como ~/.hermes/
        cprint(Colors.YELLOW, "⚠️  Backup tiene estructura '.hermes/' — extrayendo subcarpeta.")
        dest = dest.parent if dest.name == ".hermes" else dest
    elif has_hermes_root:
        cprint(Colors.YELLOW, "⚠️  Backup tiene estructura 'hermes/' — extrayendo subcarpeta.")
    elif not has_config_root:
        cprint(Colors.YELLOW, "⚠️  Este backup no tiene config.yaml en la raíz — puede no ser un backup de Hermes.")

    # ── Confirmar y restaurar ──
    if not args.force:
        print()
        confirm = input(f"  ¿Restaurar a {dest}? (s/N): ").strip().lower()
        if confirm != "s":
            cprint(Colors.YELLOW, "  Restauración cancelada.")
            return 0

    success = restore_backup(backup_path, dest, dry_run=args.dry_run, force=args.force)
    return 0 if success else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        cprint(Colors.YELLOW, "\n\n  ⏹️  Interrumpido por el usuario.")
        sys.exit(130)