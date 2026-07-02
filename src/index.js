#!/usr/bin/env node

const fs = require("fs");
const path = require("path");
const os = require("os");
const zlib = require("zlib");
const { Transform, pipeline } = require("stream");
const { promisify } = require("util");

// ─────────────────────────────────────────────
//  CONSTANTES
// ─────────────────────────────────────────────

const VERSION = "1.0.0";
const COLORS = {
  reset: "\x1b[0m",
  bold: "\x1b[1m",
  dim: "\x1b[2m",
  green: "\x1b[92m",
  yellow: "\x1b[93m",
  red: "\x1b[91m",
  cyan: "\x1b[96m",
  magenta: "\x1b[95m",
};

// ─────────────────────────────────────────────
//  COLOR UTILITY
// ─────────────────────────────────────────────

function c(color, text) {
  // No colores si se redirige output o Windows sin terminal real
  const useColor = process.stdout.isTTY && !process.env.NO_COLOR;
  return useColor ? `${COLORS[color] || ""}${text}${COLORS.reset}` : text;
}

function print(color, text) {
  console.log(c(color, text));
}

// ─────────────────────────────────────────────
//  DETECTAR HERMES HOME
// ─────────────────────────────────────────────

function detectHermesHome() {
  // 1. Variable de entorno
  if (process.env.HERMES_HOME && fs.existsSync(process.env.HERMES_HOME)) {
    return path.resolve(process.env.HERMES_HOME);
  }

  // 2. Windows: %LOCALAPPDATA%\hermes
  if (process.platform === "win32" && process.env.LOCALAPPDATA) {
    const candidate = path.join(process.env.LOCALAPPDATA, "hermes");
    if (fs.existsSync(candidate)) return candidate;
  }

  // 3. Unix: ~/.hermes
  const unixHome = path.join(os.homedir(), ".hermes");
  if (fs.existsSync(unixHome)) return unixHome;

  return null;
}

// �────────────────────────────────────────────
//  LEER ZIP (puro Node.js, sin dependencias)
// ─────────────────────────────────────────────

// Firmas ZIP
const LOCAL_FILE_HEADER_SIG = 0x04034b50;
const CENTRAL_DIR_HEADER_SIG = 0x02014b50;
const END_OF_CENTRAL_DIR_SIG = 0x06054b50;

class ZipEntry {
  constructor() {
    this.name = "";
    this.compressedSize = 0;
    this.uncompressedSize = 0;
    this.compressionMethod = 0; // 0 = stored, 8 = deflated
    this.localHeaderOffset = 0;
    this.crc32 = 0;
    this.data = null;
  }
}

function readU16(buf, offset) {
  return buf.readUInt16LE(offset);
}

function readU32(buf, offset) {
  return buf.readUInt32LE(offset);
}

function parseZip(buffer) {
  const entries = [];

  // Buscar End of Central Directory
  let eocdOffset = buffer.length - 22;
  while (eocdOffset >= 0) {
    if (readU32(buffer, eocdOffset) === END_OF_CENTRAL_DIR_SIG) break;
    eocdOffset--;
  }

  if (eocdOffset < 0) {
    throw new Error("No se encontró End of Central Directory — archivo ZIP inválido o corrupto");
  }

  const numEntries = readU16(buffer, eocdOffset + 8);
  const centralDirOffset = readU32(buffer, eocdOffset + 16);

  // Leer Central Directory
  let offset = centralDirOffset;
  for (let i = 0; i < numEntries; i++) {
    if (readU32(buffer, offset) !== CENTRAL_DIR_HEADER_SIG) {
      throw new Error(`Registro del directorio central corrupto en posición ${offset}`);
    }

    const entry = new ZipEntry();
    const nameLen = readU16(buffer, offset + 28);
    const extraLen = readU16(buffer, offset + 30);
    const commentLen = readU16(buffer, offset + 32);

    entry.name = buffer.toString("utf8", offset + 46, offset + 46 + nameLen);
    entry.compressionMethod = readU16(buffer, offset + 10);
    entry.compressedSize = readU32(buffer, offset + 20);
    entry.uncompressedSize = readU32(buffer, offset + 24);
    entry.crc32 = readU32(buffer, offset + 16);
    entry.localHeaderOffset = readU32(buffer, offset + 42);

    entries.push(entry);
    offset += 46 + nameLen + extraLen + commentLen;
  }

  // Leer datos de cada entrada desde los Local File Headers
  for (const entry of entries) {
    if (entry.name.endsWith("/")) continue; // directorio
    if (entry.uncompressedSize === 0) continue;

    const localOffset = entry.localHeaderOffset;
    const nameLen = readU16(buffer, localOffset + 26);
    const extraLen = readU16(buffer, localOffset + 28);
    const dataOffset = localOffset + 30 + nameLen + extraLen;

    const compressedData = buffer.slice(dataOffset, dataOffset + entry.compressedSize);

    if (entry.compressionMethod === 0) {
      // Stored (sin comprimir)
      entry.data = compressedData;
    } else if (entry.compressionMethod === 8) {
      // Deflated (comprimido)
      entry.data = zlib.inflateRawSync(compressedData);
    } else {
      throw new Error(`Método de compresión no soportado: ${entry.compressionMethod} en ${entry.name}`);
    }
  }

  return entries;
}

// ─────────────────────────────────────────────
//  LISTAR BACKUP
// ─────────────────────────────────────────────

function listBackup(filePath) {
  if (!fs.existsSync(filePath)) {
    print("red", `✗ ERROR: No se encuentra el archivo: ${filePath}`);
    return false;
  }

  const buffer = fs.readFileSync(filePath);
  let entries;
  try {
    entries = parseZip(buffer);
  } catch (e) {
    print("red", `✗ ERROR: '${path.basename(filePath)}' no es un ZIP válido (${e.message})`);
    return false;
  }

  const stats = fs.statSync(filePath);
  const sizeMB = (stats.size / (1024 * 1024)).toFixed(1);

  print("cyan", `\n${"=".repeat(60)}`);
  print("cyan", `📦  BACKUP: ${path.basename(filePath)}`);
  print("cyan", `   Tamaño: ${sizeMB} MB`);
  print("cyan", `   Modificado: ${stats.mtime.toISOString().replace("T", " ").slice(0, 19)}`);
  print("cyan", `${"=".repeat(60)}\n`);

  // Categorizar
  const categories = {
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
  };

  for (const entry of entries) {
    if (entry.name.endsWith("/")) continue;
    const f = entry.name;

    if (f === "config.yaml" || f.startsWith("config.yaml.bak")) {
      categories["⚙️  Config"].push(entry);
    } else if (f === ".env" || f === "auth.json" || f === "auth.lock") {
      categories["🔐 Auth & Secrets"].push(entry);
    } else if (f === "state.db") {
      categories["🗄️  Base de datos"].push(entry);
    } else if (f.startsWith("skills/")) {
      categories["🧠 Skills"].push(entry);
    } else if (f.startsWith("sessions/")) {
      categories["📝 Sesiones"].push(entry);
    } else if (f.startsWith("logs/")) {
      categories["📋 Logs"].push(entry);
    } else if (f.startsWith("cron/")) {
      categories["📂 Cron"].push(entry);
    } else if (f.startsWith("memories/")) {
      categories["📁 Memorias"].push(entry);
    } else if (f.startsWith("bin/")) {
      categories["📦 Binarios"].push(entry);
    } else {
      categories["📄 Otros"].push(entry);
    }
  }

  let totalItems = 0;
  for (const [cat, items] of Object.entries(categories)) {
    if (items.length > 0) {
      const totalSize = items.reduce((s, e) => s + e.uncompressedSize, 0);
      const sizeStr = totalSize > 1024 * 1024
        ? ` (${(totalSize / (1024 * 1024)).toFixed(1)} MB)`
        : ` (${(totalSize / 1024).toFixed(0)} KB)`;

      print("yellow", `  ${cat}: ${items.length} archivo(s)${sizeStr}`);

      const showItems = items.length <= 5 ? items : items.slice(0, 3);
      for (const item of showItems) {
        const sz = item.uncompressedSize;
        const szStr = sz > 1024 ? `${(sz / 1024).toFixed(0)} KB` : `${sz} B`;
        console.log(`     └─ ${item.name} (${szStr})`);
      }
      if (items.length > 5) {
        console.log(`     └─ ... y ${items.length - 3} más`);
      }
      totalItems += items.length;
    }
  }

  print("cyan", `\n  📊 Total: ${totalItems} archivos\n`);
  return true;
}

// ─────────────────────────────────────────────
//  VERIFICAR BACKUP
// ─────────────────────────────────────────────

function verifyBackup(filePath) {
  try {
    const buffer = fs.readFileSync(filePath);
    const entries = parseZip(buffer);
    const names = entries.map((e) => e.name);
    const essential = ["config.yaml", ".env", "state.db"];
    const missing = essential.filter((e) => !names.includes(e));
    return missing.length < 3; // Al menos algo esencial
  } catch {
    return false;
  }
}

// ─────────────────────────────────────────────
//  EXTRAER
// ─────────────────────────────────────────────

function extractAll(buffer, destPath, onProgress) {
  const entries = parseZip(buffer);
  const nonDirs = entries.filter((e) => !e.name.endsWith("/") && e.uncompressedSize > 0);
  const total = nonDirs.length;

  for (let i = 0; i < total; i++) {
    const entry = nonDirs[i];
    const fullPath = path.join(destPath, entry.name);
    const dir = path.dirname(fullPath);

    if (!fs.existsSync(dir)) {
      fs.mkdirSync(dir, { recursive: true });
    }

    fs.writeFileSync(fullPath, entry.data);

    if (onProgress && total > 10 && (i % Math.max(1, Math.floor(total / 20)) === 0 || i === total - 1)) {
      onProgress(i + 1, total);
    }
  }

  return total;
}

// ─────────────────────────────────────────────
//  RESTAURAR
// ─────────────────────────────────────────────

function restoreBackup(backupPath, dest, dryRun = false, force = false) {
  if (!fs.existsSync(backupPath)) {
    print("red", `✗ ERROR: No se encuentra el archivo: ${backupPath}`);
    return false;
  }

  if (!verifyBackup(backupPath)) {
    print("red", "✗ ERROR: El backup parece inválido o corrupto.");
    return false;
  }

  const stats = fs.statSync(backupPath);
  const sizeMB = (stats.size / (1024 * 1024)).toFixed(1);

  print("cyan", `\n${"=".repeat(60)}`);
  print("cyan", `🔁  RESTAURANDO BACKUP`);
  print("cyan", `   Origen:  ${path.basename(backupPath)} (${sizeMB} MB)`);
  print("cyan", `   Destino: ${dest}`);
  print("cyan", `${"=".repeat(60)}\n`);

  // Verificar destino
  if (!fs.existsSync(dest)) {
    if (dryRun) {
      print("yellow", `   [SIMULACIÓN] Se crearía el directorio: ${dest}`);
    } else {
      fs.mkdirSync(dest, { recursive: true });
      print("green", `✓ Directorio creado: ${dest}`);
    }
  }

  // Archivos que causarían conflicto
  const conflictFiles = ["config.yaml", ".env", "state.db", "auth.json"];
  const existingConflicts = conflictFiles.filter((f) => fs.existsSync(path.join(dest, f)));

  if (existingConflicts.length > 0 && !force && !dryRun) {
    print("yellow", "\n⚠️  SE ENCONTRARON ARCHIVOS EXISTENTES:");
    for (const f of existingConflicts) {
      const fpath = path.join(dest, f);
      const size = fs.statSync(fpath).size;
      const mtime = fs.statSync(fpath).mtime.toISOString().replace("T", " ").slice(0, 19);
      console.log(`     └─ ${f} (${(size / 1024).toFixed(0)} KB, modificado ${mtime})`);
    }
    print("yellow", "");
    return "prompt_overwrite"; // señal para que el caller maneje el prompt
  }

  // Extraer
  try {
    const buffer = fs.readFileSync(backupPath);

    if (dryRun) {
      const entries = parseZip(buffer);
      const nonDirs = entries.filter((e) => !e.name.endsWith("/") && e.uncompressedSize > 0);
      const dirs = new Set();

      for (const e of nonDirs) {
        const parent = path.dirname(e.name);
        if (parent && parent !== ".") dirs.add(parent);
      }

      print("yellow", "\n  [SIMULACIÓN] Modo simulación — no se escribirá nada.");
      print("yellow", `  [SIMULACIÓN] Se extraerían ${nonDirs.length} archivos a ${dest}`);

      const sortedDirs = [...dirs].sort();
      for (const d of sortedDirs) {
        console.log(`     └─ ${d}/`);
      }
      console.log(`\n  Total: ${nonDirs.length} archivos en ${sortedDirs.length} carpetas`);
      return true;
    }

    let errors = 0;
    let extracted = 0;

    try {
      extracted = extractAll(buffer, dest, (current, total) => {
        const pct = Math.floor((current * 100) / total);
        const barLen = 30;
        const filled = Math.floor((barLen * current) / total);
        const bar = "█".repeat(filled) + "░".repeat(barLen - filled);
        process.stdout.write(`\r  [${bar}] ${pct}% (${current}/${total})`);
      });
      console.log();
    } catch (e) {
      print("red", `\n  ✗ Error extrayendo archivos: ${e.message}`);
      errors++;
    }

    if (errors > 0) {
      print("red", `\n  ⚠️  ${errors} error(es) durante la extracción.`);
    } else {
      print("green", `\n✓  Extraídos ${extracted} archivos correctamente.`);
    }

    // Post-restauración
    console.log();
    print("yellow", "📋  NOTAS POST-RESTAURACIÓN:");
    console.log("  • Si Hermes Agent está corriendo, reinícialo para que los cambios tomen efecto.");
    console.log("  • Si restauraste .env, verifica que las credenciales sigan siendo válidas.");
    console.log("  • Este restaurador es independiente — no necesita Hermes ni nada más.");
    console.log();

    return true;
  } catch (e) {
    print("red", `\n✗ ERROR FATAL: ${e.message}`);
    return false;
  }
}

// ─────────────────────────────────────────────
//  BANNER
// ─────────────────────────────────────────────

function showBanner() {
  console.log(c("cyan", `╔══════════════════════════════════════════════════╗`));
  console.log(c("cyan", `║        🪄  HERMES BACKUP RESTORER  🪄          ║`));
  console.log(c("cyan", `║      Versión ${VERSION} — Restaurador autónomo       ║`));
  console.log(c("cyan", `║      No requiere Hermes Agent instalado          ║`));
  console.log(c("cyan", `╚══════════════════════════════════════════════════╝`));
  console.log();
}

// ─────────────────────────────────────────────
//  INTERFAZ INTERACTIVA
// ─────────────────────────────────────────────

function findBackups() {
  const searchDirs = [
    path.join(os.homedir(), "hermes-backups"),
    path.join(os.homedir(), "Desktop"),
    path.join(os.homedir(), "Downloads"),
  ];

  const results = [];
  for (const dir of searchDirs) {
    if (fs.existsSync(dir)) {
      const files = fs.readdirSync(dir).filter((f) => f.startsWith("hermes-full-") && f.endsWith(".zip"));
      for (const f of files.sort().reverse()) {
        results.push(path.join(dir, f));
      }
    }
  }
  return results;
}

function ask(question) {
  return new Promise((resolve) => {
    process.stdout.write(c("bold", `\n  ${question}`));
    process.stdin.once("data", (data) => {
      resolve(data.toString().trim());
    });
  });
}

async function interactiveMode() {
  print("bold", "🔍  MODO INTERACTIVO\n");

  const backups = findBackups();

  if (backups.length > 0) {
    print("green", "  📦 Backups encontrados:");
    for (let i = 0; i < backups.length; i++) {
      const size = (fs.statSync(backups[i]).size / (1024 * 1024)).toFixed(1);
      console.log(`     [${i + 1}] ${path.basename(backups[i])} (${size} MB)`);
    }
    console.log();

    const answer = await ask("  Selecciona un backup (número) o escribe la ruta manualmente: ");
    if (/^\d+$/.test(answer)) {
      const idx = parseInt(answer) - 1;
      if (idx >= 0 && idx < backups.length) {
        return backups[idx];
      }
    } else if (answer.length > 0) {
      return answer;
    }
    print("red", "  ✗ Operación cancelada.");
    return null;
  } else {
    print("yellow", "  No se encontraron backups automáticos.");
    const ruta = await ask("  Introduce la ruta al archivo .zip del backup: ");
    if (!ruta) {
      print("red", "  ✗ Operación cancelada.");
      return null;
    }
    return ruta;
  }
}

// ─────────────────────────────────────────────
//  HELP
// ─────────────────────────────────────────────

function showHelp() {
  showBanner();
  // pkg compila a .exe: process.argv[0] tiene la ruta al exe
  const basename = path.basename(process.argv[0], ".exe");

  console.log(c("bold", "USO:"));
  console.log(`  ${basename}                         ` + c("dim", "Modo interactivo"));
  console.log(`  ${basename} backup.zip              ` + c("dim", "Restaura al HERMES_HOME detectado"));
  console.log(`  ${basename} backup.zip -o D:\\dest   ` + c("dim", "Ruta personalizada"));
  console.log(`  ${basename} backup.zip --dry-run    ` + c("dim", "Simulación"));
  console.log(`  ${basename} --list backup.zip       ` + c("dim", "Inspeccionar backup"));
  console.log(`  ${basename} --help                  ` + c("dim", "Esta ayuda"));
  console.log();
  console.log(c("bold", "EJEMPLOS:"));
  console.log(`  ${basename}.exe                         ` + c("dim", "Modo interactivo"));
  console.log(`  ${basename}.exe backup.zip              ` + c("dim", "Restaura directo"));
  console.log(`  ${basename}.exe --list backup.zip       ` + c("dim", "Ver contenido"));
  console.log(`  ${basename}.exe backup.zip -o D:\\backup ` + c("dim", "A carpeta específica"));
  console.log();
  console.log(c("bold", "CARACTERÍSTICAS:"));
  console.log("  • 0 dependencias externas — ZIP puro en Node.js");
  console.log("  • Archivo único .exe portable");
  console.log("  • Funciona en Windows y Linux");
  console.log("  • Detecta HERMES_HOME automáticamente");
  console.log("  • Modo interactivo con selección de backup");
  console.log("  • Modo simulación (dry-run) sin riesgos");
  console.log("  • No necesita Hermes Agent, ni Python, ni nada");
  console.log("  • Use --guide para ver la guía completa");
  console.log();
}

// ─────────────────────────────────────────────
//  GUIDE
// ─────────────────────────────────────────────

function showGuide() {
  showBanner();
  const basename = path.basename(process.argv[0], ".exe");

  const guide = `
🪄  GUÍA COMPLETA — HERMES BACKUP RESTORE

═══════════════════════════════════════════════
  CÓMO RESTAURAR TUS BACKUPS DE HERMES AGENT
═══════════════════════════════════════════════

●  Rápido: abre una terminal (cmd o PowerShell) y escribe:

     ${basename}.exe

   El programa buscará automáticamente los backups en tu
   carpeta ~/hermes-backups/ y te guiará paso a paso.

───────────────────────────────────────────────
COMANDOS ÚTILES
───────────────────────────────────────────────

  ${basename}.exe                         →  Modo interactivo
  ${basename}.exe backup.zip              →  Restaura directo
  ${basename}.exe backup.zip -o D:\\ruta   →  A carpeta específica
  ${basename}.exe --list backup.zip       →  Ver contenido del backup
  ${basename}.exe backup.zip --dry-run    →  Simular sin escribir
  ${basename}.exe backup.zip --force      →  Sobrescribir sin preguntar
  ${basename}.exe --guide                 →  Esta guía

───────────────────────────────────────────────
RUTAS IMPORTANTES
───────────────────────────────────────────────

  Restaurador:  Desktop\\${basename}.exe
  Backups:      ~/hermes-backups/\\*.zip
  Destino:      %LOCALAPPDATA%\\hermes  (Windows)
                ~/.hermes              (Linux/Mac)

───────────────────────────────────────────────
SI NO TIENES EL .EXE
───────────────────────────────────────────────

  Desde Python 3 (ya instalado):

     python Desktop\\\\hermes_restore.py backup.zip

───────────────────────────────────────────────
DESPUÉS DE RESTAURAR
───────────────────────────────────────────────

  Si Hermes Agent estaba corriendo, ciérralo y ábrelo
  de nuevo para que los cambios tengan efecto.

═══════════════════════════════════════════════
  Guía incorporada v1.0 — no necesita internet
═══════════════════════════════════════════════
`;
  console.log(guide);
}

// ─────────────────────────────────────────────
//  MAIN
// ─────────────────────────────────────────────

async function main() {
  const args = process.argv.slice(2);

  // Help
  if (args.includes("--help") || args.includes("-h")) {
    showHelp();
    return 0;
  }

  // Guide
  if (args.includes("--guide") || args.includes("-g")) {
    showGuide();
    return 0;
  }

  // Parse flags
  const dryRun = args.includes("--dry-run");
  const force = args.includes("--force") || args.includes("-f");
  const listMode = args.includes("--list") || args.includes("-l");

  // Extraer backup path del argumento (el primero que no sea flag)
  const flagIndex = new Set(["--dry-run", "--force", "-f", "--list", "-l", "-o", "--output"]);
  let backupArg = null;
  let outputArg = null;

  for (let i = 0; i < args.length; i++) {
    if (args[i] === "-o" || args[i] === "--output") {
      outputArg = args[++i];
    } else if (!flagIndex.has(args[i])) {
      if (!backupArg) backupArg = args[i];
    }
  }

  showBanner();

  // ── Modo listar ──
  if (listMode) {
    if (!backupArg) {
      print("red", "✗ Debes especificar un archivo de backup con --list");
      return 1;
    }
    listBackup(path.resolve(backupArg));
    return 0;
  }

  // ── Sin argumentos: modo interactivo ──
  if (!backupArg) {
    const result = await interactiveMode();
    if (!result) return 1;
    backupArg = result;
  }

  const backupPath = path.resolve(backupArg);

  // Validar
  if (!fs.existsSync(backupPath)) {
    print("red", `\n✗ ERROR: No se encuentra el archivo: ${backupPath}`);
    return 1;
  }

  if (!backupPath.toLowerCase().endsWith(".zip")) {
    print("red", `\n✗ ERROR: El archivo debe ser .zip`);
    return 1;
  }

  print("green", `\n✓ Backup encontrado: ${backupPath}\n`);

  // Mostrar contenido si no es force
  if (!force && !dryRun) {
    listBackup(backupPath);
  }

  // ── Determinar destino ──
  let dest;
  if (outputArg) {
    dest = path.resolve(outputArg);
  } else {
    const detected = detectHermesHome();
    if (detected) {
      dest = detected;
      print("green", `✓ HERMES_HOME detectado: ${dest}`);
    } else {
      print("yellow", "⚠️  No se pudo detectar HERMES_HOME automáticamente.");
      const ruta = await ask("  Introduce el directorio de destino: ");
      if (!ruta) {
        print("red", "  ✗ Operación cancelada.");
        return 1;
      }
      dest = path.resolve(ruta);
    }
  }

  // Verificar estructura del backup
  const buffer = fs.readFileSync(backupPath);
  let entries;
  try {
    entries = parseZip(buffer);
  } catch (e) {
    print("red", `\n✗ Error leyendo ZIP: ${e.message}`);
    return 1;
  }

  const names = entries.map((e) => e.name);
  const hasDotHermesRoot = names.some((n) => n.startsWith(".hermes/"));
  const hasHermesRoot = names.some((n) => n.startsWith("hermes/"));
  const hasConfigRoot = names.includes("config.yaml");

  if (hasDotHermesRoot) {
    print("yellow", "⚠️  Backup tiene estructura '.hermes/' — ajustando destino.");
    if (path.basename(dest) === ".hermes") dest = path.dirname(dest);
  } else if (!hasConfigRoot) {
    print("yellow", "⚠️  Este backup no tiene config.yaml en la raíz — puede no ser un backup de Hermes.");
  }

  console.log();

  // ── Confirmar ──
  if (!force && !dryRun) {
    const answer = await ask(`  ¿Restaurar a ${dest}? (s/N): `);
    if (answer.toLowerCase() !== "s") {
      print("yellow", "  Restauración cancelada.");
      return 0;
    }
    console.log();
  }

  // ── Ejecutar restauración ──
  const result = restoreBackup(backupPath, dest, dryRun, force);
  if (result === "prompt_overwrite") {
    // El caller debe manejar el prompt
    const answer = await ask("  ¿Sobrescribir? (s/N): ");
    if (answer.toLowerCase() !== "s") {
      print("yellow", "  Restauración cancelada.");
      return 0;
    }
    console.log();
    const finalResult = restoreBackup(backupPath, dest, dryRun, true);
    return finalResult ? 0 : 1;
  }

  return result ? 0 : 1;
}

// ─────────────────────────────────────────────
//  ENTRY POINT
// ─────────────────────────────────────────────

main()
  .then((code) => process.exit(code))
  .catch((e) => {
    console.error(c("red", `\n✗ Error inesperado: ${e.message}`));
    process.exit(1);
  });