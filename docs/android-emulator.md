# Ver tus datos reales en el emulador

El emulador de Android Studio está dentro de tu computador y solo acepta conexiones de él. Por eso
no hacen falta Tailscale ni clave. **No uses LDPlayer con datos reales:** abre su puerto de
depuración a toda la red wifi. Déjalo para la demo.

## Cada vez que quieras usarla

1. Abre **Trip Settlement** en el escritorio: es el dashboard.
2. Abre **Trip Settlement - App Android**: abre el emulador, lo conecta y muestra la app. Tarda
   cerca de un minuto.

Para terminar, cierra el emulador y la ventana del dashboard. Sin el acceso directo, el segundo
paso es:

```powershell
.venv\Scripts\python scripts\start_android_app.py
```

## Solo la primera vez, o si se borró la app

En la app pulsa **Conexión**, escribe `http://127.0.0.1:8000`, deja la clave vacía y pulsa
**Conectar**. La clave solo hace falta [desde un celular](android-phone.md).
