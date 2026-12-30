# Conectar una hoja de Google Sheets

La app usa datos ficticios salvo que se pida lo contrario. Para usar una hoja
propia hace falta una cuenta de servicio: un acceso aparte que solo puede abrir
las hojas que se compartan con él. La app pide permiso de solo lectura.

## 1. Crear el acceso (una sola vez)

1. Entra en <https://console.cloud.google.com> y crea un proyecto.
2. Busca **Google Sheets API** y pulsa **Habilitar**.
3. En **IAM y administración → Cuentas de servicio**, crea una cuenta. No le
   asignes ningún rol.
4. Abre la cuenta y entra en **Claves → Agregar clave → Crear clave nueva → JSON**.
   Se descarga un archivo.
5. Mueve ese archivo a `data/private/` con el nombre `credentials.json`.
6. En la hoja, pulsa **Compartir** y añade el correo de la cuenta de servicio
   como **Lector**.

La clave es como una contraseña: no se envía, no se pega en un chat y no se sube
a GitHub. Si se filtra, bórrala en la misma pantalla y crea otra.

## 2. Configurar

En `data/private/`, que Git ignora:

`settings.json` (el identificador es la parte larga de la dirección de la hoja):

```json
{
  "spreadsheet_id": "IDENTIFICADOR_DE_LA_HOJA",
  "sheet_name": "Registros",
  "lunch_per_day": 15000
}
```

`rates.csv` (`*` es la tarifa general; el nombre debe ser igual al de la hoja):

```csv
driver_id,amount,valid_from
*,50000,2026-01-01
Nombre Del Conductor,65000,2026-01-01
```

## 3. Ejecutar

```powershell
$env:TRIP_DATA="private"; .venv\Scripts\python -m uvicorn web.app:app
```

Abre <http://127.0.0.1:8000> y pulsa **Actualizar datos**. Los viajes se guardan
en `data/private/trips.csv` y siguen ahí al reiniciar.

Para volver a la demo en la misma terminal:

```powershell
$env:TRIP_DATA="demo"; .venv\Scripts\python -m uvicorn web.app:app
```

La app no tiene inicio de sesión: con datos reales, úsala solo en tu equipo.
