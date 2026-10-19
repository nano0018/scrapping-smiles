# Hoymiles (S-Miles Cloud) scraper

Extrae las plantas fotovoltaicas de una cuenta de [Hoymiles S-Miles Cloud](https://global.hoymiles.com/website/login),
valida cada una con unas reglas definidas y exporta el resultado a Excel.

## Qué valida

Para cada planta:

1. **Módulos:** a las horas de comprobación (por defecto 09:00, 11:00, 12:00 y 14:00), como mucho un módulo puede estar
   a 0 W, y la potencia de la planta debe cuadrar con la suma de los módulos.
2. **Dispositivos:** el DTU y todos los microinversores deben tener el estado de alarma *Normal*. También se reporta
   la versión de firmware.

Las plantas se agrupan por el filtro de la web (`/website/plant?status=N`):

| status | Significado |
|---|---|
| 0 | Sin alarma |
| 1 | Con alarma |
| 7 | Plantas con problemas (incluye las 5 de `status=9`, «Abnormal grid») |

El detalle de los endpoints está en [`docs/endpoints.md`](docs/endpoints.md).

## Instalación

Requiere Python 3.11 o superior.

```powershell
.\setup.ps1            # Windows: crea .venv e instala dependencias
.\setup.ps1 -Browser   # además descarga Chromium para Playwright
```

```bash
./setup.sh             # Linux/macOS
./setup.sh --browser
```

Después, rellena el fichero `.env` (se crea desde `.env.example`):

```
HOYMILES_USER=tu_usuario
HOYMILES_PASSWORD=tu_contraseña
REQUESTS_PER_SECOND=1
```

`.env` y `.auth/` están en `.gitignore`: las credenciales y el token nunca se versionan.

## Uso

Activa el entorno (`.venv\Scripts\Activate.ps1` o `source .venv/bin/activate`) o llama al intérprete del `.venv` directamente.

### Validar un grupo de plantas

```powershell
python -m hoymiles_scraper.main                  # status=0, fecha por defecto
python -m hoymiles_scraper.main --status 7       # plantas con status=7
python -m hoymiles_scraper.main --date 2026-10-15 --hours 09:00 11:00 14:00
python -m hoymiles_scraper.main --limit 5        # prueba con las 5 primeras
python -m hoymiles_scraper.main --sid 12406770   # solo estas plantas, por sid
```

Genera `hoymiles_<fecha>.xlsx` (o `hoymiles_<fecha>_status<N>.xlsx` si `--status` no es 0).

### Revisión histórica de plantas con alarma (status=1)

Para cada planta busca, desde su fecha de alta (`create_at`), el primer día con generación a las 11:00 y aplica
las reglas de módulos ese día (09:00, 11:00 y 14:00). Cuesta una petición por día explorado.

```powershell
python -m hoymiles_scraper.historico
python -m hoymiles_scraper.historico --max-dias 30 --hours 09:00 11:00 14:00
python -m hoymiles_scraper.historico --nuevo     # ignora el Excel existente y empieza de cero
python -m hoymiles_scraper.historico --sid 10177040  # revisa solo estas plantas y actualiza su fila
```

Guarda el avance en `hoymiles_historico_status1.xlsx` cada 10 plantas. Si se interrumpe, al volver a lanzarlo
retoma las plantas que faltan.

### Revisar a ojo las plantas con fallo

```powershell
python recon/review.py hoymiles_2026-10-15.xlsx --lote 5 --filtro "módulos"
```

Abre en el navegador, por lotes, las plantas con fallo del Excel. La primera vez pide iniciar sesión a mano y guarda la
sesión en `.auth/state.json`.

## Excel de salida

- **Plantas:** `sid`, `nombre`, `enlace`, estado de alarmas, firmware del DTU, potencia por módulo y de planta en cada
  hora, `modulos_ok` y `motivo_fallo`.
- **Resumen:** fecha, horas, plantas procesadas, OK, con fallo, con error y duración.
- **Errores:** plantas cuya petición falló.

## Estructura

```
src/hoymiles_scraper/
  config.py      # .env y parámetros
  auth.py        # login con Playwright, token en .auth/
  client.py      # httpx + tenacity: reintentos, backoff, rate limit
  endpoints/     # stations.py (listado), curves.py (curvas protobuf)
  validate.py    # reglas de validación
  export.py      # Excel (pandas/openpyxl)
  main.py        # CLI de validación
  historico.py   # CLI de revisión histórica
recon/           # scripts de reconocimiento y revisión manual
docs/            # documentación de endpoints
tests/           # pytest, sin red
```

## Límites y buenas prácticas

- Máximo ~1 petición por segundo, con backoff exponencial ante 429/5xx; se detiene tras 5 errores seguidos.
- Si aparece un CAPTCHA o bloqueo anti-bot, hay que detenerse: no se intenta evadirlo.
- Los umbrales de «relativamente igual» y las horas de comprobación se siguen afinando con datos reales.

## Tests

```powershell
pip install -e ".[dev]"
pytest
```
