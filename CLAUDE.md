# Trip Settlement

## Propósito

Proyecto de portafolio: un dashboard que presenta a una junta directiva los
resultados de viajes de carga por quincena (ingresos, costos y utilidad neta).
Todos los datos son ficticios.

## Arquitectura

FastAPI + HTML/JS sin frameworks ni paso de compilación. Sin base de datos.

`data/demo/` → `settlement/` (validar y calcular) → `web/app.py` (API JSON) → `web/static/` (pantalla)

- `settlement/periods.py`: quincena (1–15 y 16–fin de mes) o mes de una fecha.
- `settlement/rates.py`: tarifa del conductor vigente en la fecha del viaje. `*` es
  la tarifa general, para quien no tiene una propia.
- `settlement/trips.py`: lee y valida los CSV; un viaje inválido indica su línea.
  Un importe vacío no es cero: deja el viaje pendiente, visible pero sin sumar.
- `settlement/sheet.py`: convierte las filas de la hoja de cálculo en viajes. Busca
  las columnas por nombre, ignora plantillas vacías y reúne todos los errores.
- `settlement/summary.py`: costos, utilidad, margen, variaciones, totales y rankings.
  Sin web ni archivos.
  Usa el pago anotado en el viaje (`driver_pay`) y, si está vacío, la tarifa.
  Un pago distinto de la tarifa marca el viaje como especial. Resta un almuerzo
  por conductor y día trabajado; no se reparte entre viajes, vehículos ni clientes.
- `settlement/table.py`: lectura común de tablas de la hoja; reúne todos los errores.
- `settlement/records.py`: las demás pestañas (todas opcionales) y las columnas que
  se conservan. La cédula y el teléfono nunca se guardan. Usa `expenses.py`,
  `fuel.py`, `credits.py`, `documents.py` y `personal.py`.
  Un gasto cuenta completo el día en que se paga. Las cuotas de los créditos no se
  restan, para no contar dos veces la compra. Lo familiar nunca se suma a la empresa.
- `settlement/fleet.py`: resultado, kilómetros y consumo por vehículo. Un día sin
  dato del GPS no es cero: el consumo queda sin calcular.
- `settlement/invoices.py`: lee facturas electrónicas (.zip o .xml). No son gastos
  por sí solas; las de combustible cuentan como tanqueo si no estaban anotadas.
- `settlement/tolls.py`: compara los peajes anotados con los facturados. Solo informa:
  nunca cambia los viajes ni la utilidad.
- `settlement/day.py`: viajes, kilómetros, peajes y tanqueos de cada día, con filtros. El inicio muestra
  ayer o, si no hubo viajes, el último día que los tenga. Lo anotado y lo facturado van en columnas
  separadas; un dato que falta no es cero. El tanqueo anotado sale de `Control Combustible`: el
  combustible de un viaje es un costo asignado, no un tanqueo.
- Viaje pagado tarde (`Fecha Pago`): solo el pago cambia de quincena; el ingreso y la
  utilidad siguen en la fecha del viaje.
- `web/app.py`: rutas `/api/periods...`, por quincena o por mes
  (`?by=month`). Al iniciar carga `trips.csv`; si es inválido, la app no arranca.
  `POST /api/update` (botón «Actualizar datos») lee la
  hoja y reemplaza los datos en memoria; si hay errores, conserva los anteriores.
- `web/gps.py`: kilómetros diarios del GPS, solo al pulsar su botón. La API también da
  órdenes a los camiones: aquí solo se permite entrar y leer kilómetros.
- `web/gmail.py`: trae facturas del correo, solo lectura y solo con su botón. Pasos en
  `docs/gmail.md`.
- `web/invoice_sheet.py`: único lugar que escribe en Google Sheets. Solo añade filas a las
  pestañas `Facturas` y `Peajes` de un archivo aparte; nunca cambia ni borra.
- `web/storage.py`: lo que se guarda en `data/private/`. La demo nunca se escribe.
- `web/static/`: `app.js` (períodos y resumen) y `sections.js` (las demás secciones).
  La pantalla no calcula: pide los totales al servidor.
- Logo: `data/private/logo.png`, opcional y solo con datos reales. La demo nunca lo muestra.
- `web/source.py`: origen de los datos. Por defecto, la demo (`data/demo/sheet.csv`).
  Con `TRIP_DATA=private`, Google Sheets en solo lectura, con la configuración de
  `data/private/` (ignorada por Git). Pasos en `docs/google-sheets.md`.
- `web/access.py`: con datos reales, este computador entra sin clave; desde fuera hace falta la
  clave de acceso y solo se pueden leer el resumen y los registros de cada día. Una ruta nueva queda cerrada desde fuera.
  `data/private/` guarda solo la huella de la clave. Pasos en `docs/access-key.md`.
- `scripts/generate_demo_data.py`: regenera (sobrescribe) `data/demo/`; semilla fija.
- `scripts/start_dashboard.py`: abre el dashboard con datos reales y el navegador; lo usa el
  acceso directo del escritorio. Al cerrar su ventana, se apaga.
- `scripts/create_access_key.py`: crea o reemplaza la clave. La ejecuta el usuario, porque
  muestra la clave una sola vez.
- `scripts/start_android_app.py`: abre el emulador de Android Studio, lo conecta y abre la app; lo
  usa otro acceso directo del escritorio.
- `tests/`: pytest, un archivo por módulo.
- `android/`: app de Android (Kotlin y Jetpack Compose, desde Android 9). Solo consulta y no
  calcula: los totales los da el servidor. Datos reales: solo en un celular propio o en el
  emulador de Android Studio. LDPlayer, solo demo: abre su puerto de depuración a la red.
  Nunca lleva el logo, direcciones ni claves. `android/local.properties` (ruta del SDK) no se sube.
  `DashboardApi.kt` (lee el servidor; sin una conexión guardada, rechaza los datos reales),
  `Connection.kt` y `ConnectionScreen.kt` (dirección de Tailscale y clave, o el cable del
  emulador sin clave; las escribe el usuario), `SecretFile.kt` (un archivo cifrado),
  `SummaryReader.kt` (pregunta y, sin conexión, usa la copia guardada), `SavedSummaries.kt` y
  `DeviceCipher.kt` (último resumen de quincena y de mes, cifrado y fuera de las copias de
  seguridad; cada copia sabe de qué dashboard es, y se borra si la clave ya no sirve),
  `SummaryViewModel.kt` (lo elegido), `Summary.kt` (datos), `Format.kt` (textos),
  `Day.kt` y `DayCard.kt` (un día), `HomeScreen.kt` (inicio: el último día y los botones),
  `RecordsScreen.kt` (días anteriores con filtros; no se guardan en el celular), `SummaryScreen.kt`
  (quincena o mes), `Page.kt` (piezas comunes) y `Theme.kt` (los colores de `web/static/style.css`: cambiar
  ambos juntos).
- `tests/test_android_contract.py`: avisa si cambia la API que usa la app.

## Comandos

En PowerShell, desde la raíz del proyecto:

```powershell
python -m venv .venv                                        # solo la primera vez
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn web.app:app --reload        # http://127.0.0.1:8000
.venv\Scripts\python -m pytest                               # siempre con datos demo
.venv\Scripts\python scripts\generate_demo_data.py          # regenerar datos demo
```

App de Android, desde `android/`, con un emulador o celular conectado:

```powershell
$env:JAVA_HOME = "D:\Android\jbr"                            # el Java de Android Studio
.\gradlew installDebug                                      # instalar la app
.\gradlew testDebugUnitTest                                 # pruebas sin dispositivo
.\gradlew connectedDebugAndroidTest                         # pruebas en el dispositivo
.\gradlew lintDebug                                         # revisar el código
.\gradlew installRelease                                    # versión para el celular propio
.\gradlew --stop                                            # no dejar Gradle encendido
```

Datos reales: `docs/android-emulator.md` y, desde un celular, `docs/android-phone.md`.
`connectedDebugAndroidTest` desinstala la app y borra la conexión guardada.

Para ver la demo en la app, desde la raíz. La demo usa el puerto 8001 para no confundirla con
los datos reales (8000). `reverse` se repite cada vez que se abre el emulador:

```powershell
D:\AndroidSDK\platform-tools\adb reverse tcp:8001 tcp:8001
$env:TRIP_DATA="demo"; .venv\Scripts\python -m uvicorn web.app:app --port 8001
```

## Reglas

- Nunca subir datos reales, credenciales ni nombres de la empresa.
- El dinero se maneja en pesos enteros (`int`), nunca `float`.
- Los cálculos van en `settlement/`, separados de la web.
- El usuario define el producto y las reglas; Claude implementa, explica lo
  importante y hace 2 preguntas de comprensión en cada entrega.
- Trabajar en cambios pequeños, con pruebas, y pedir permiso antes de cada
  commit o push.
