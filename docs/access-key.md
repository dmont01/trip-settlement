# Clave de acceso

La app de Android la usa para leer el resumen con datos reales: mira
[android-phone.md](android-phone.md). En tu computador, el
dashboard se sigue abriendo sin clave. La demo no usa clave, porque sus datos son ficticios.

## Crear la clave

```powershell
.venv\Scripts\python scripts\create_access_key.py
```

Se muestra una sola vez. El computador guarda solo su huella en `data/private/access_key.sha256`:
sirve para comprobar la clave, pero no para recuperarla.

## Qué permite

| Desde | Sin clave | Con clave |
| --- | --- | --- |
| Tu computador | Todo | Todo |
| Fuera | Nada | Solo leer el resumen y los registros de cada día (con placas), sin botones |

## Si pierdes la clave o el celular

Ejecuta otra vez el mismo comando y responde `si`: la clave anterior deja de funcionar al
instante. Para cerrar el acceso del todo, borra `data/private/access_key.sha256`.

El dashboard solo escucha en tu computador. Nunca lo abras con `--host 0.0.0.0`: otros equipos
de la red podrían hacerse pasar por el tuyo.
