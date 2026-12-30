# Trip Settlement

## Propósito

Proyecto de portafolio: un dashboard que presenta a una junta directiva los
resultados de viajes de carga por quincena (ingresos, costos y utilidad neta).
Todos los datos son ficticios.

## Arquitectura

FastAPI + HTML/JS sin frameworks ni paso de compilación. Sin base de datos.

`data/demo/*.csv` → `settlement/` (validar y calcular) → `web/app.py` (API JSON) → `web/static/` (pantalla)

- `settlement/periods.py`: quincena de una fecha (1–15 y 16–fin de mes).
- `settlement/rates.py`: tarifa del conductor vigente en la fecha del viaje.
- `settlement/trips.py`: lee y valida los CSV; un viaje inválido indica su línea.
- `settlement/summary.py`: costos, utilidad, totales y rankings. Sin web ni archivos.
- `web/app.py`: rutas `/api/periods...`. Carga los CSV una sola vez al iniciar:
  si cambian, hay que reiniciar; si son inválidos, la app no arranca.
- `scripts/generate_demo_data.py`: regenera (sobrescribe) `data/demo/`; semilla fija.
- `tests/`: pytest, un archivo por módulo.

## Comandos

En PowerShell, desde la raíz del proyecto:

```powershell
python -m venv .venv                                        # solo la primera vez
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn web.app:app --reload        # http://127.0.0.1:8000
.venv\Scripts\python -m pytest
.venv\Scripts\python scripts\generate_demo_data.py          # regenerar datos demo
```

## Reglas

- Nunca subir datos reales, credenciales ni nombres de la empresa.
- El dinero se maneja en pesos enteros (`int`), nunca `float`.
- Los cálculos van en `settlement/`, separados de la web.
- El usuario define el producto y las reglas; Claude implementa, explica lo
  importante y hace 2 preguntas de comprensión en cada entrega.
- Trabajar en cambios pequeños, con pruebas, y pedir permiso antes de cada
  commit o push.
