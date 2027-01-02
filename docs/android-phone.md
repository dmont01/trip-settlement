# Ver tus datos reales en el celular

El dashboard sigue abierto solo en tu computador. [Tailscale](https://tailscale.com) crea una red
privada entre tus equipos, y la app entra por ahí con tu [clave de acceso](access-key.md).
Solo puede leer el resumen. Hace falta Android 9 o posterior.

## 1. En el computador (una sola vez)

1. Instala Tailscale desde <https://tailscale.com/download/windows> e inicia sesión. El plan
   gratuito es solo para uso no comercial.
2. En <https://console.tailscale.com/admin/machines>, abre el menú de tu computador, elige
   **Edit machine name** y ponle un nombre neutro, como `equipo`. Hazlo antes de seguir: al
   activar HTTPS, ese nombre queda en un registro público. **Nunca uses el nombre de la empresa.**
3. En <https://console.tailscale.com/admin/dns>, activa **MagicDNS** y luego **Enable HTTPS**.
4. Comparte el dashboard con tu red privada:

   ```powershell
   & "C:\Program Files\Tailscale\tailscale.exe" serve --bg http://127.0.0.1:8000
   ```

5. Copia la dirección `https://….ts.net` que aparece aquí:

   ```powershell
   & "C:\Program Files\Tailscale\tailscale.exe" serve status
   ```

6. Crea tu clave:

   ```powershell
   .venv\Scripts\python scripts\create_access_key.py
   ```

El paso 4 se conserva al reiniciar. Si el dashboard está cerrado, desde el celular no hay nada
que ver. **No uses `tailscale funnel`**, que publica en Internet, ni `serve --tcp`, porque el
servidor no sabría que la petición viene de fuera.

## 2. En el celular

1. Instala Tailscale desde Google Play, entra con la misma cuenta y actívalo.
2. En Ajustes → Acerca del teléfono, toca siete veces **Número de compilación**. Después activa
   **Depuración por USB** en Opciones de desarrollador.
3. Conecta el cable, acepta el aviso del celular y cierra los emuladores. Desde `android/`:

   ```powershell
   $env:JAVA_HOME = "D:\Android\jbr"
   .\gradlew installRelease
   .\gradlew --stop
   ```

4. Desactiva **Depuración por USB**: ya no hace falta.

## 3. Conectar

Abre el dashboard en el computador. En la app pulsa **Conexión**, escribe la dirección y la clave,
y pulsa **Conectar**. Debe desaparecer «Datos ficticios de demostración» y los totales deben ser
iguales a los de la web.

Para comprobar que funciona fuera de casa, apaga el wifi del celular y pulsa **Reintentar** o
vuelve a abrir la app.

## Si pierdes el celular

1. Crea otra clave en el computador: la anterior deja de funcionar al instante.
2. En <https://console.tailscale.com/admin/machines>, elimina el celular de tu red.

El último resumen guardado en el celular está cifrado, pero la app lo muestra a quien pueda
desbloquear el teléfono. Se borra cuando la app intenta conectarse con la clave anterior.

## Dejar de compartir

```powershell
& "C:\Program Files\Tailscale\tailscale.exe" serve reset
```
