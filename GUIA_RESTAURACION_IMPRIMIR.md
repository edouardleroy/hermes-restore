# GUÍA RÁPIDA — RESTAURAR HERMES

---

## 🪄 Un solo comando

```
hermes-restore.exe
```

Eso es todo. El programa busca tus backups solo.

---

## 📋 Hoja de referencia

| Quiero... | Comando |
|-----------|---------|
| Modo interactivo | `hermes-restore.exe` |
| Restaurar directo | `hermes-restore.exe backup.zip` |
| Restaurar a otra carpeta | `hermes-restore.exe backup.zip -o D:\carpeta` |
| Ver qué hay dentro | `hermes-restore.exe --list backup.zip` |
| Simular sin escribir | `hermes-restore.exe backup.zip --dry-run` |
| Forzar sobrescritura | `hermes-restore.exe backup.zip --force` |
| Ayuda | `hermes-restore.exe --help` |

---

## 📍 Rutas importantes

| Elemento | Ruta |
|----------|------|
| Restaurador | `C:\Users\Mango\Desktop\hermes-restore.exe` |
| Backups | `C:\Users\Mango\hermes-backups\` |
| Hermes (destino) | `C:\Users\Mango\AppData\Local\hermes` |

---

## 🔁 Si no tienes el .exe

```
python C:\Users\Mango\Desktop\hermes_restore.py backup.zip
```

(Python 3.11 ya instalado en este equipo)

---

## ⚠️ Después de restaurar

Si Hermes estaba corriendo → **ciérralo y ábrelo de nuevo**.