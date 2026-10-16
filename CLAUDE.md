# Hoymiles (S-Miles Cloud) scraper

## Objetivo
Extraer datos de las plantas fotovoltaicas **sin alarma** de la cuenta de Hoymiles S-Miles Cloud,
validarlas una a una y exportar el resultado a **Excel**.

- Web: https://global.hoymiles.com/website/login
- Vista de interés: https://global.hoymiles.com/website/plant?status=0 (plantas sin alarma)
- Frontend: Vue.js. Backend REST en `https://neapi.hoymiles.com`

## Endpoints conocidos
| Uso | Método | URL | Payload |
|---|---|---|---|
| Listado de plantas | POST | `https://neapi.hoymiles.com/pvm/api/0/station/select_by_page` | `{"page": 1, "page_size": 100}` |

- `page_size` está limitado a **100** por el backend → hay que paginar hasta agotar resultados.
- Hay más endpoints (detalle por planta, etc.) **sin documentar todavía** → descubrirlos en la Fase 1.
- Por confirmar: endpoint de login, cómo se cifra/hashea la contraseña en el payload,
  dónde se guarda el token (cookie / localStorage) y en qué header viaja.
- Por confirmar: cómo se aplica el filtro `status=0` en la llamada a la API (¿campo en el payload?).

## Restricciones
- Requiere login con la cuenta del usuario. Credenciales **solo** en `.env`
  (`HOYMILES_USER`, `HOYMILES_PASSWORD`). Nunca imprimirlas en logs, nunca commitearlas.
  `.env` y `.auth/` van en `.gitignore`.
- No hay CAPTCHA ni robots.txt, pero el backend puede limitar peticiones:
  máximo ~1 petición/segundo, backoff exponencial ante 429/5xx, detener ante errores repetidos.
- Si aparece CAPTCHA o bloqueo anti-bot: **detenerse y avisar**, no intentar evadirlo.

## Plan de trabajo
### Fase 1 — Reconocimiento (Playwright, navegador visible)
1. Script `recon/capture.py`: abre el login en modo headed; el usuario inicia sesión a mano
   (o se usan las credenciales del `.env`); se navega a `/website/plant?status=0` y a una planta.
2. Registrar todas las peticiones a `neapi.hoymiles.com` (`page.on("request"/"response")`)
   y guardar HAR + JSON de respuestas de ejemplo en `recon/samples/`.
3. Documentar en `docs/endpoints.md`: URL, método, headers obligatorios, payload, paginación,
   estructura de respuesta, endpoint de login y manejo del token.
4. **Parar aquí** y mostrar `docs/endpoints.md` al usuario antes de seguir.

### Fase 2 — Estrategia
Preferir HTTP directo con `httpx`. Si el login es complicado de replicar, usar el esquema
híbrido: Playwright solo para el login → extraer token → `httpx` para lo demás.

### Fase 3 — Construcción
```
src/hoymiles_scraper/
  config.py      # carga .env y parámetros (rate limit, rutas)
  auth.py        # login, cache del token en .auth/, renovación ante 401
  client.py      # httpx + tenacity: reintentos, backoff, rate limit
  endpoints/     # una función por recurso (stations.py, station_detail.py, ...)
  models.py      # pydantic: valida respuestas, falla claro si cambia el esquema
  validate.py    # reglas de validación por planta (definir con el usuario)
  export.py      # Excel con pandas/openpyxl: hoja de datos + hoja de resumen/errores
  main.py        # CLI
tests/           # pytest con fixtures desde recon/samples/ (sin red)
```

### Fase 4 — Validación
- Comparar una muestra contra lo que muestra la UI.
- Log por ejecución: plantas procesadas, errores, duración.

## Convenciones
- Python 3.11+, entorno con `uv` o `venv`, dependencias en `pyproject.toml`.
- Dependencias: playwright, httpx, pydantic, python-dotenv, tenacity, pandas, openpyxl.
- Código y comentarios en español o inglés, pero consistentes. Mensajes al usuario en español.

## Reglas de validación (definidas con el usuario)
1. **Módulos** (histograma de `/plant/detail/{sid}/layout`): hacia las 11:00 cada módulo debe dar > 0 **o** ser relativamente igual a los demás.
   Ej. sid 12406770, 2026-10-16 11:05: 302.2, 301.8, 199.9, 319.3 W → planta 1.12 kW (= suma).
2. **Dispositivos** (`/plant/detail/{sid}/devices`): todos (DTU y micros) con estado de alarma *Normal*; se reporta también la versión de firmware.
   Fuente: `pvm/api/0/station/select_device_of_tree` (`warn_data.warn == false`, `soft_ver`).
- Umbral de "relativamente igual" y hora/ventana exactas: pendiente de afinar con datos reales.

## Pendiente de definir con el usuario
- Columnas del Excel (propuesta, el usuario ya pidió añadir el enlace): `sid`, `nombre`, `enlace`
  (`https://global.hoymiles.com/website/plant/detail/{sid}/layout`), `alarma_dispositivos_ok`, `firmware_dtu`,
  `modulos_ok`, potencia por módulo a las 11:00, `potencia_planta_kW` (también a las ~11:00, no la potencia actual), `motivo_fallo`. Confirmar con el usuario.