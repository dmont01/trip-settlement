# Ver tus datos reales en el emulador

El emulador de Android Studio está dentro de tu computador y solo acepta conexiones de él. Por eso
no hacen falta Tailscale ni clave. **No uses LDPlayer con datos reales:** abre su puerto de
depuración a toda la red wifi. Déjalo para la demo.

## Cada vez que quieras usarla

1. Abre el dashboard con tu acceso directo del escritorio.
2. Abre el emulador. La ventana de PowerShell queda ocupada mientras lo uses:

   ```powershell
   D:\AndroidSDK\emulator\emulator.exe -avd Medium_Phone_API_37.0 -port 5580 -no-snapshot
   ```

3. En otra ventana, conecta el emulador con tu computador. El comando espera a que esté listo:

   ```powershell
   D:\AndroidSDK\platform-tools\adb.exe -s emulator-5580 wait-for-device reverse tcp:8000 tcp:8000
   ```

4. Abre la app **Trip Settlement**. Si dice que no pudo conectar, pulsa **Reintentar**.

Para terminar, cierra el emulador y el dashboard.

## Solo la primera vez, o si se borró la app

En la app pulsa **Conexión**, escribe `http://127.0.0.1:8000`, deja la clave vacía y pulsa
**Conectar**. La clave solo hace falta [desde un celular](android-phone.md).
