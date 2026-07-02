# 🪄 Hermes Backup Restore Guide

Una guía visual y práctica para restaurar tus backups de Hermes Agent.

---

## 📦 ¿Qué necesitas?

| Archivo | Dónde está |
|---------|-----------|
| `hermes-restore.exe` | Escritorio (`C:\Users\Mango\Desktop\`) |
| `hermes-full-XXXXXXXX.zip` | `C:\Users\Mango\hermes-backups\` |

Solo necesitas esos dos archivos. **No necesitas Python, Node.js, ni Hermes instalado.**

---

## 🚀 Método 1: Restauración automática (recomendado)

1. **Abre una terminal** (cmd.exe o PowerShell)
2. **Ejecuta:**

```cmd
C:\Users\Mango\Desktop\hermes-restore.exe
```

3. El programa buscará backups automáticamente y te mostrará una lista:

```
  📦 Backups encontrados:
     [1] hermes-full-20260702_031201.zip (43.0 MB)
     [2] hermes-full-20260701_230502.zip (42.5 MB)

  Selecciona un backup (número) o escribe la ruta manualmente: 1
```

4. Confirma la restauración y ¡listo!

---

## 🎯 Método 2: Restauración directa (sabes lo que haces)

```cmd
# Restaurar al HERMES_HOME detectado (%LOCALAPPDATA%\hermes)
hermes-restore.exe C:\Users\Mango\hermes-backups\hermes-full-20260702_031201.zip

# Restaurar a una carpeta específica
hermes-restore.exe backup.zip -o D:\MiNuevoHermes

# Forzar sobrescritura (no pregunta)
hermes-restore.exe backup.zip -o D:\Hermes --force
```

---

## 👁️ Método 3: Solo inspeccionar (ver qué hay dentro)

```cmd
hermes-restore.exe --list C:\Users\Mango\hermes-backups\hermes-full-20260702_031201.zip
```

Esto te muestra:

```
📦  BACKUP: hermes-full-20260702_031201.zip (43.0 MB)
  ⚙️  Config: 3 archivos
  🔐 Auth & Secrets: 3 archivos
  🗄️  Base de datos: 27.7 MB
  🧠 Skills: 591 archivos
  📝 Sesiones: 12 archivos
  📋 Logs: 11 archivos
  📂 Cron: 5 archivos
  📁 Memorias: 4 archivos
  📦 Binarios: 71.2 MB
  📄 Otros: 39 archivos
  📊 Total: 672 archivos
```

---

## 🧪 Método 4: Simulación (prueba sin riesgo)

```cmd
hermes-restore.exe backup.zip --dry-run
```

Muestra **exactamente** qué archivos y carpetas se crearían, sin tocar nada en disco.

---

## ❓ ¿Qué hacer si...?

### ...no tengo el `hermes-restore.exe`

Si perdiste el `.exe`, aún puedes restaurar el backup con **Python** (que ya tienes instalado):

```cmd
python C:\Users\Mango\Desktop\hermes_restore.py C:\Users\Mango\hermes-backups\backup.zip
```

### ...no tengo ni Python ni el .exe

Copia el archivo `hermes-restore.exe` en un USB desde otro equipo, o descarga Node.js y compila:

```cmd
npm install -g pkg
git clone <https://github.com/NousResearch/hermes-agent>  # o descarga el código fuente
cd hermes-restore-app
npx pkg . --targets node18-win-x64 --output hermes-restore.exe
```

### ...el backup está corrupto

El restaurador te avisará:

```
✗ ERROR: El backup parece inválido o corrupto.
```

Prueba con otro backup, o usa `--list` para ver si al menos se puede leer el índice.

### ...Hermes Agent está corriendo

Puedes restaurar igual — el `.exe` solo escribe archivos. Pero los cambios no se verán hasta que **reinicies Hermes**:
- Cierra la terminal/ventana de Hermes
- Vuelve a abrir Hermes

### ...quiero moverme a otro PC

1. Copia `backup.zip` al otro PC
2. Copia `hermes-restore.exe` al otro PC
3. Ejecuta:
   ```cmd
   hermes-restore.exe backup.zip -o C:\Users\TuUsuario\AppData\Local\hermes
   ```
4. Instala Hermes Agent en ese PC (`pip install hermes-agent`)
5. Listo — arranca con toda tu configuración, sesiones y skills

---

## 📁 Estructura de archivos

Después de restaurar, tu carpeta Hermes tendrá esta estructura:

```
%LOCALAPPDATA%\hermes\
├── config.yaml        → Configuración principal
├── .env               → Credenciales y variables de entorno
├── state.db           → Sesiones e historial
├── auth.json          → Tokens de autenticación
├── cron/              → Trabajos programados
├── skills/            → Skills personalizados
├── sessions/          → Transcripciones de sesiones
├── memories/          → Memorias persistentes
├── logs/              → Registros de actividad
├── bin/               → Binarios auxiliares (uv)
└── ...otros archivos
```

---

## 💡 Consejos

- ✅ Guarda `hermes-restore.exe` junto a tus backups
- ✅ Antes de restaurar sobre un Hermes existente, haz un backup nuevo
- ✅ Usa `--dry-run` la primera vez para ver qué va a pasar
- ✅ Si restauras en un PC nuevo, instala Hermes Agent DESPUÉS de la restauración

---

*Creado el 2026-07-02 — Guía independiente, no necesita agente ni internet*