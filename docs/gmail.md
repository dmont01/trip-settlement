# Traer las facturas desde Gmail

La app busca en tu correo los archivos `.zip` y `.xml` de facturas electrónicas. Solo lo
hace cuando pulsas el botón y solo con permiso de **lectura**: no puede enviar, cambiar
ni borrar correos. No guarda los mensajes, solo los datos de las facturas.

## 1. Crear el acceso (una sola vez)

Hazlo con **la misma cuenta de Gmail donde llegan las facturas**.

1. Entra en <https://console.cloud.google.com/auth/overview/personal>. El modo
   **Personal** solo permite entrar a tu propia cuenta y el permiso no vence cada 7 días.
   Tiene que ser un proyecto nuevo: uno que ya esté configurado no se puede cambiar.
2. Crea el cliente. Si pregunta el tipo de aplicación, elige **Aplicación de escritorio**.
3. Descarga el archivo JSON, muévelo a `data/private/` y llámalo `gmail_client.json`.
4. En ese mismo proyecto, busca **Gmail API** y pulsa **Habilitar**.

Si el modo Personal no aparece, configura la app como **Externa** y pulsa **Publicar
aplicación**. Google mostrará un aviso de «app no verificada»: es tu propia app. Sin
publicarla, el permiso vence cada 7 días.

### Una segunda cuenta

El modo Personal solo admite la cuenta que lo creó. Para otra cuenta, repite los pasos
entrando a Google con ella y guarda el archivo como `gmail_client_2.json`. Aparece el
botón **Conectar Gmail 2**, y puedes buscar en una o en las dos.

## 2. Conectar

1. Abre la app con tus datos reales y entra en **Facturas**.
2. Pulsa **Conectar Gmail** y acepta el permiso en la página de Google.
3. Elige hoy, ayer, una fecha o un mes, y pulsa **Buscar en Gmail**.

Las fechas son las del correo, no las de la factura. No se busca en spam ni en la
papelera. Una factura repetida no se añade dos veces.

Google permite leer unos 75 correos con factura por minuto. Si un mes tiene más, la app
espera y continúa sola. Un mes se lee día por día y cada día queda guardado: si cierras
la página, vuelve a buscar y se completa lo que falta.

Debajo de los botones se ve cuándo fue la última búsqueda completa de cada cuenta y qué
día de correos leyó. La app nunca busca sola: solo cuando pulsas el botón.

`gmail_client.json` y `gmail_token.json` son como contraseñas: no se envían ni se suben.
Para retirar el permiso, entra en <https://myaccount.google.com/connections> y borra
`data/private/gmail_token.json`.

## 3. Guardarlas también en Google Sheets (opcional)

Lo más seguro es usar **un archivo aparte**: la app puede escribir en él, y el archivo
principal sigue en solo lectura.

1. Crea un archivo de Google Sheets con dos pestañas vacías: `Facturas` y `Peajes`.
2. Compártelo como **Editor** con el correo de la cuenta de servicio.
3. En `data/private/settings.json`, añade su identificador:

```json
"invoices_spreadsheet_id": "IDENTIFICADOR_DEL_ARCHIVO_DE_FACTURAS"
```

Al reiniciar aparece el botón **Guardar en Google Sheets**. Solo añade al final las
facturas que faltan; nunca cambia ni borra lo que ya está escrito.

## 4. Peajes reales

La sección **Peajes** compara lo anotado en los viajes con las facturas de cada paso. Solo
informa: no cambia los viajes ni la utilidad. La diferencia usa los días con el mismo
número de pasos en los dos lados, porque una factura que falta no es un ahorro.

Para reconocer las facturas de un vehículo que no tiene viajes, añade su placa en
`data/private/settings.json`:

```json
"other_plates": ["ABC123"]
```
