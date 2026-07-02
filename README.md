# 🪄 Hermes Backup Restorer

**Restaurador autónomo de backups de [Hermes Agent](https://hermes-agent.nousresearch.com). No necesita Hermes, Python ni Node.js — solo un `.exe`.**

Un solo comando para restaurar tu agente completo: configuración, credenciales, sesiones, skills, memorias, cron jobs, historial y más.

---

## 📦 Descarga

| Archivo | Link | Tamaño |
|---------|------|--------|
| `hermes-restore.exe` (Windows) | [Descargar última release](https://github.com/jodedore/hermes-restore/releases/latest) | ~36 MB |
| `hermes_restore.py` (Python alternativo) | [Ver en el repo](src/hermes_restore.py) | ~18 KB |

> ⚡ El `.exe` es **portable**: no necesita instalación, ni Node.js, ni Python, ni Hermes Agent.

---

## 🚀 Uso rápido

```cmd
# Abre una terminal (cmd o PowerShell) y escribe:
hermes-restore.exe
```

El programa buscará automáticamente tus backups y te guiará paso a paso.

### Comandos

| Comando | Qué hace |
|---------|----------|
| `hermes-restore.exe` | **Modo interactivo** — busca backups solo |
| `hermes-restore.exe backup.zip` | Restaura al `HERMES_HOME` detectado |
| `hermes-restore.exe backup.zip -o D:\ruta` | Restaura a una carpeta específica |
| `hermes-restore.exe --list backup.zip` | Muestra el contenido del backup |
| `hermes-restore.exe backup.zip --dry-run` | Simulación sin escribir nada |
| `hermes-restore.exe backup.zip --force` | Sobrescribe sin preguntar |
| `hermes-restore.exe --guide` | Guía completa incorporada |

---

## 📋 ¿Qué restaura?

| Componente | Incluido |
|------------|:--------:|
| `config.yaml` | ✅ |
| `.env` (credenciales) | ✅ |
| `state.db` (sesiones SQLite) | ✅ |
| `auth.json` (tokens OAuth) | ✅ |
| `cron/` (trabajos programados) | ✅ |
| `skills/` (skills personalizados) | ✅ |
| `sessions/` (transcripciones) | ✅ |
| `memories/` (memorias persistentes) | ✅ |
| `logs/` | ✅ |
| `bin/` (uv, uvx) | ✅ |

---

## 🛠️ Cómo compilar desde código

```bash
# Requiere Node.js 18+
npm install -g pkg
git clone https://github.com/jodedore/hermes-restore
cd hermes-restore-app
npx pkg . --targets node18-win-x64 --output dist/hermes-restore.exe
```

También puedes ejecutar directamente con Node.js:

```bash
node src/index.js
```

O usar la versión Python:

```bash
python src/hermes_restore.py
```

---

## 📁 Estructura del proyecto

```
hermes-restore-app/
├── src/
│   ├── index.js              # Aplicación principal (Node.js, 0 dependencias)
│   └── hermes_restore.py     # Versión alternativa en Python
├── dist/
│   └── hermes-restore.exe    # Ejecutable compilado (en releases)
├── GUIA_RESTAURACION.md      # Guía completa
├── GUIA_RESTAURACION_IMPRIMIR.md  # Hoja de referencia
├── package.json
└── README.md
```

---

## 🔐 Seguridad

- **0 dependencias externas** — el ZIP se parsea manualmente, sin librerías de terceros
- **No necesita internet** — funciona completamente offline
- **No envía datos a ningún lado** — es 100% local
- **Pregunta antes de sobrescribir** — a menos que uses `--force`
- **Modo `--dry-run`** — simula la restauración sin tocar archivos

---

## ❓ FAQ

**¿Puedo usarlo sin Hermes Agent instalado?**
Sí. El restaurador solo escribe archivos en la carpeta que le indiques. Después instalas Hermes y lo arranca con todo restaurado.

**¿Funciona en Linux/Mac?**
El `.exe` es para Windows, pero el código fuente (`index.js` o `hermes_restore.py`) funciona en cualquier sistema. Compila con `pkg --targets node18-linux-x64` para Linux.

**¿Qué pasa si el backup está corrupto?**
El restaurador verifica la integridad del ZIP y te avisa antes de intentar extraer.

**¿Puedo restaurar solo algunas partes?**
Usa `--list` para ver el contenido, luego extrae manualmente los archivos que necesites del ZIP.

---

## 📝 Licencia

MIT — haz lo que quieras con esto.

---

*Creado para Hermes Agent — independiente, portable, confiable.*