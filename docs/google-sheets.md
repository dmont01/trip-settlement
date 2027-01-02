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

Con datos reales, el dashboard completo solo se abre en tu equipo. Desde fuera hace falta una
clave y solo se ve el resumen: mira [access-key.md](access-key.md).

## 4. Otras pestañas (opcionales)

La app busca estas pestañas por su nombre y las columnas por su título. Si una no
existe, esa parte queda vacía. Si una fila está mal, no cambia nada y se indica cuál.

| Pestaña | Columnas |
|---|---|
| `Gastos Vehículos` | Fecha Pago, Placa, Tipo, Descripción, Proveedor, Valor, Estado (Pagado o Pendiente), Factura |
| `Control Combustible` | Fecha, Placa, Galones, Precio / Galón, Valor Tanqueado y, opcional, Tanque Lleno (Sí) |
| `Créditos` | N° Crédito, Fecha, Entidad, Concepto, Placa, Valor Financiado, N° Cuotas, Valor Cuota, Primer Vencimiento |
| `Pagos Créditos` | Fecha Pago, N° Crédito, Valor Pagado |
| `Vehículos` | Placa, Vencimiento SOAT, Vencimiento Tecnicomecánica, Estado |
| `Conductores` | Nombre Conductor, Vencimiento ARL |
| `Tarifas` | Conductor (o «Todos»), Tarifa, Desde |
| `Familia y Personal` | Fecha, Grupo (Familia o Personal), Persona, Concepto, Valor |

En la pestaña de viajes, la columna opcional `Fecha Pago` sirve para un viaje que se
registró tarde: solo el pago al conductor pasa a esa quincena.

Una tarifa nueva se añade en otra fila con su fecha; los viajes anteriores no cambian.

## 5. Kilómetros del GPS (opcional)

Con `data/private/gps.json`, la sección «Vehículos» muestra el botón **Traer
kilómetros del GPS**. Solo pide los días terminados que faltan. Cada camión lleva su
propia cuenta, y `plate` debe ser la placa como está en la hoja:

```json
{
  "host": "DIRECCION_DE_LA_API",
  "trucks": {
    "camion-1": { "account": "CUENTA", "secret_key": "CLAVE", "imei": "IMEI", "plate": "PLACA" }
  }
}
```

## 6. Facturas electrónicas (opcional)

En «Facturas», elige los archivos `.zip` o `.xml` que llegan al correo. Se guardan solo
en `data/private/invoices.json` y cada factura se añade una sola vez.
