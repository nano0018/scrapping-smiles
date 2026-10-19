# Endpoints Hoymiles (S-Miles Cloud) — Fase 1

Fuente: `recon/hoymiles.har` + `recon/samples/*.json` (captura del 2026-10-16).
Base: `https://neapi.hoymiles.com`. Todas las llamadas son `POST` con JSON (`Content-Type: application/json; charset=UTF-8`).
Envoltorio de respuesta común: `{"status": "0", "message": "success", "data": ...}` (`status` es **string**; `"0"` = OK).

## Headers
| Header | Valor | Nota |
|---|---|---|
| `authorization` | `3.<token>` | Token de sesión devuelto por el login. Sin prefijo `Bearer`. |
| `language` | `en-us` | |
| `Origin` / `Referer` | `https://global.hoymiles.com` | Enviados por el navegador; probar si son obligatorios. |
| `Cookie` | `_ga...` | Solo analítica; probablemente irrelevante. |

## Login (⚠ no replicable sin ingeniería inversa)
1. `POST /iam/pub/3/auth/pre-insp` — body `{"u": "<usuario>"}`. Devuelve datos para el desafío (cuerpo **no capturado**).
2. `POST /iam/pub/3/auth/login` — body `{"u": "<usuario>", "ch": "<hash>.<base64>", "n": "<nonce hex>"}`.
   La contraseña **no viaja directa**: es un esquema challenge-response (`ch` = `<hex32>.<base64 de 32 bytes>`, `n` = nonce de 32 hex).
   Respuesta (cuerpo **no capturado**): contiene el token que luego va en `authorization`.

Pendiente: leer el JS del frontend para ver cómo se calcula `ch`, o usar el esquema híbrido (Playwright hace el login y extrae el token). Dónde se guarda el token (localStorage/cookie) tampoco está confirmado.

Tras el login el frontend llama a: `iam/api/1/user/me`, `iam/api/0/user/qlcfg`, `iam/api/0/res/qmrt`, `iam/api/0/app/myapp`, `mc/api/0/read/s_c` (perfil/menús; no necesarios).

## Listado de plantas — CORRECCIÓN al CLAUDE.md
La vista `/website/plant?status=0` **no usa** `station/select_by_page`:
con `{"status":0,"page":1,"page_size":100}` devuelve `total: 0, list: []`.
El listado real lo da:

### `POST /monitor/api/0/ng/station/flsw`
Request: `{"type": <int>, "page": 1, "page_size": 100}` (100 es el máximo; la UI usa 20 por defecto).
Response `data`: `{"page", "page_size", "total", "list": [...]}`; cada item:
```json
{"id": 12406770, "name": "46619231", "last_at": "2026-10-16 16:31", "classify": 1,
 "warn_data": {"s_ustable": false, "s_uid": false, "l3_warn": false, "g_warn": false, "dl": false, "s_uoff": false}}
```
`id` = `sid` de la planta. Valores de `type` observados (por pestaña/filtro de la UI) y su `total`:

| type | total | Hipótesis (verificar con la UI) |
|---|---|---|
| 0 | 347 | **sin alarma** (= `status=0`; 370 en la captura inicial) |
| 1 | 143 | con alarma (123 en la captura inicial) |
| 7 | 20 | **confirmado** (= `status=7`; 17 en la captura inicial). Disjunto de 0 y 1 |
| 9 | 5 | **confirmado**: fallo concreto «Abnormal grid»; subconjunto de `type=7` |
| 3, 5 | 0 | por confirmar |

370 + 123 + 17 = 510 = `station_v3/count_p_a` y `classify_s_a` (total de plantas), de ahí la hipótesis. **Confirmar** qué pestaña de la UI dispara cada `type`.
Paginación: `page` desde 1 hasta `ceil(total/page_size)`.

Otros endpoints de la cabecera de la lista (resúmenes, no necesarios): `pvm/api/0/station_v3/classify_s_a` (`data: [{classify:1,total:510}]`), `station_v3/count_p_a` (`data: 510`), `pvm/api/0/statistics/count_station_state`, `pvm-data/api/0/statistics/count_station_eq`, `count_station_total_eq`.

## Detalle de planta (`/website/plant/detail/{sid}/layout`, sid de ejemplo 12406770)
Todos reciben el sid como `{"id": sid}` o `{"sid": sid}` (varía por endpoint).

| Endpoint | Request | Contenido útil para validar |
|---|---|---|
| `pvm/api/0/station/find` | `{"id"}` | Ficha: `name`, `status` (40), `capacitor` (kWp), `latitude/longitude`, `tz_name`, `create_at`, `is_reflux`, `warn_data`, `lack`, `owner_list`, `config`… |
| `pvm-data/api/0/station/data/count_station_real_data` | `{"sid"}` | Producción: `real_power` (W), `today_eq`, `month_eq`, `year_eq`, `total_eq`, `data_time`, `last_data_time`, `is_null`, `reflux_station_data{pv_power, grid_power, load_power…}` |
| `pvm/api/0/station/count_device` | `{"id"}` | Conteo de equipos: `dtu_num`, `mi_num`, `inv_num`, `meter_num`, `bms_num`… |
| `pvm/api/0/station/select_device_of_tree` | `{"id"}` | Árbol DTU → microinversores con `warn_data{connect, warn}`, `model_no`, `soft_ver`, `hard_ver` |
| `pvm/api/0/station_v3/tree_g_a` | `{"sid"}` | Árbol resumido: id, sn, type, `dev_model` |
| `pvm/api/0/dev/dtu/select_all` | `{"id"}` | DTUs con sus micros y `port_array` |
| `pvm/api/0/dev/dtu/find` | `{"sid","id": dtu_id}` | Ficha DTU: `sn`, versiones, `mi_num`, `update_at`… |
| `pvm/api/0/dev/micro/select_by_station` | `{"page":1,"page_size":1000,"show_warn":0,"sid"}` | Lista de micros: `sn`, `warn_data`, `model_no`, versiones, `port_array`, `dtu_sn` |
| `pvm/api/0/dev/micro/find` | `{"sid","id": micro_id}` | Ficha micro: `warn_data{warn, connect}` |
| `pvm/api/0/dev/layout/select_all` | `{"id"}` | Posición de cada módulo (`mi_sn`, `port`, `x`, `y`) |
| `pvm/api/0/dev/array/select_all`, `dev/array_v3/v3_g_c` | `{"id"}` / `{"sid"}` | Arreglos/layout visual (ángulo, orientación) |
| `pvm/api/0/station/setting_rule` | `{"sid"}` | Reglas de config (balance, reflux, grid_type) |
| `monitor/api/0/ng/dev/fldw` | `{"sid","sn","page":1,"page_size":10}` | Alarmas por dispositivo (`list` vacío = sin alarmas) |
| `pvm-data/api/0/module/data/select_module_day_data` | (ver HAR) | Datos por módulo del día |
| `pvm-data/api/0/module/data/down_module_day_data` | (ver HAR) | Descarga datos del día por módulo |
| `pvm-data/api/0/module/data/count_eq_by_station` | (ver HAR) | Energía por módulo |
| `pvm-data/api/0/station/data/count_playback_power_by_day` / `_by_week` | (ver HAR) | Curva de potencia (día/semana) |
| `pvm-data/api/0/micro/data/count_by_day` | (ver HAR) | Energía por micro y día |
| `pvm-data/api/0/indicators/data/cci_g_a`, `cid_g_a` | `{"sid","dev_type",...}` | Indicadores (medidor, etc.) |

Candidatos más probables para "validar" una planta: `station/find` + `count_station_real_data` + `select_device_of_tree` (conexión/alarma por equipo) + `dev/micro/select_by_station`.

## Rate limit / errores
- Todas las respuestas capturadas fueron 200. Sin 429 observados (la UI dispara ~10–20 llamadas en paralelo al abrir una planta).
- Un `POST /pvm-stat/api/0/stat/station_device_g_c` salió con status `-1` (abortada por la navegación, no un error del backend).

## Huecos / pendiente de confirmar
1. Cuerpo de `pre-insp` y `login` (no capturado: el handler no pudo leerlo; el HAR tampoco lo guardó) → cómo se calcula `ch`, y dónde queda el token.
2. Qué `type` de `flsw` corresponde a "sin alarma". Hipótesis: `0`.
3. Payloads exactos de los endpoints `pvm-data/...` marcados "(ver HAR)".
4. Si `authorization` caduca (¿qué código devuelve el backend?) para implementar la renovación ante 401.
5. Si `Origin`/`Referer` son obligatorios.

## Notas de seguridad
`recon/hoymiles.har` y `recon/samples/` contienen token y datos del login: están en `.gitignore`, no se commitean.
