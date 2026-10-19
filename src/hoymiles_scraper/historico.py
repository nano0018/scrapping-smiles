"""Revisión de plantas con alarma (status=1): primer día con generación desde create_at y validación ese día.

Para ahorrar peticiones, cada día candidato cuesta 1 petición (curva de planta). Solo cuando hay generación
se pide la curva de módulos (1 más) y se aplican las reglas de módulos en unas pocas horas del día."""
import argparse
import logging
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from . import config
from .client import Client
from .endpoints.curves import modules_power_from, station_curve
from .endpoints.stations import list_stations
from .export import to_excel
from .validate import DEAD_W, check_modules

HOURS = ["09:00", "11:00", "14:00"]
REF_HOUR = "11:00"
MAX_DIAS = 30  # días a explorar desde create_at antes de dar la planta por sin generación
log = logging.getLogger("hoymiles")


def first_generation_day(client, sid: int, start: date, max_dias: int):
    """Explora día a día desde `start` (1 petición/día). Devuelve (primer día con cualquier generación,
    día de revisión, curva de ese día, días consultados). El día de revisión es el primero con generación a la
    hora de referencia (REF_HOUR): el de alta suele ser parcial (instalación a media jornada) y no sirve para
    comparar módulos. Cualquiera de los dos es None si no aparece en max_dias."""
    first_any = None
    for n in range(max_dias):
        day = start + timedelta(days=n)
        raw = client.post("/pvm-data/api/0/station/data/count_playback_power_by_day",
                          {"sid": sid, "date": day.isoformat(), "pb_ver": 1}, raw=True)
        try:
            curve = station_curve(raw)
        except Exception:  # día sin datos: respuesta vacía / sin campos
            continue
        if curve and max(curve.values()) > DEAD_W:
            first_any = first_any or day
            if curve.get(REF_HOUR, 0.0) > DEAD_W:
                return first_any, day, curve, n + 1
    return first_any, None, None, max_dias


def process(client, st: dict, hours: list[str], max_dias: int) -> dict:
    sid = st["id"]
    info = client.post("/pvm/api/0/station/find", {"id": sid})
    created = date.fromisoformat(info["create_at"][:10])
    row = {"sid": sid, "nombre": st.get("name") or info["name"], "enlace": config.PLANT_URL.format(sid=sid),
           "create_at": created.isoformat()}
    first_any, day, curve, consultados = first_generation_day(client, sid, created, max_dias)
    row["dias_consultados"] = consultados
    row["primer_dia_con_datos"] = first_any.isoformat() if first_any else None
    if day is None:
        row.update(dia_revisado=None, modulos_ok=False, motivo_fallo=(
            f"sin generación en los primeros {max_dias} días desde create_at" if first_any is None
            else f"solo generación parcial (no a las {REF_HOUR}) en {max_dias} días"))
        return row
    row["dia_revisado"] = day.isoformat()
    mods = client.post("/pvm-data/api/0/module/data/down_module_day_data",
                       {"sid": sid, "date": day.isoformat(), "pb_ver": 1}, raw=True)
    fails, ok = [], True
    for h in hours:
        try:
            m = modules_power_from(mods, h)
        except ValueError:
            row[f"modulos_W_{h}"] = row[f"planta_kW_{h}"] = None
            fails.append(f"{h}: sin dato")
            continue
        s = curve.get(h, 0.0)
        row[f"modulos_W_{h}"] = " | ".join(f"{p:g}" for _, p in sorted(m.items()))
        row[f"planta_kW_{h}"] = round(s / 1000, 2)
        f = check_modules(m, s)
        ok &= not f
        fails += [f"{h}: {x}" for x in f]
    row["modulos_ok"] = ok
    row["motivo_fallo"] = "; ".join(fails)
    return row


def main():
    ap = argparse.ArgumentParser(description="Revisa el primer día con generación de las plantas con alarma (status=1)")
    ap.add_argument("--status", type=int, default=1)
    ap.add_argument("--hours", nargs="+", default=HOURS)
    ap.add_argument("--max-dias", type=int, default=MAX_DIAS)
    ap.add_argument("--sid", type=int, nargs="+", help="procesar solo estos sid (ignora --status) y actualizar su fila en el Excel")
    ap.add_argument("--limit", type=int, help="solo las N primeras plantas (pruebas)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--nuevo", action="store_true", help="ignora el Excel existente y empieza de cero")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    out = Path(a.out or f"hoymiles_historico_status{a.status}.xlsx")
    rows = []
    if out.exists() and not a.nuevo:  # reanudar: las plantas ya guardadas no se vuelven a pedir
        prev = pd.read_excel(out, sheet_name="Plantas")
        rows = prev.astype(object).where(prev.notna(), None).to_dict("records")
        log.info("Reanudando: %d plantas ya procesadas en %s", len(rows), out)
    t0, client = time.monotonic(), Client()
    if a.sid:  # a mano: se vuelven a procesar aunque ya estén en el Excel, y su fila anterior se sustituye
        rows = [r for r in rows if r["sid"] not in a.sid]
        stations = [{"id": s, "name": None} for s in a.sid]
        log.info("%d plantas indicadas a mano (--sid)", len(stations))
    else:
        done = {r["sid"] for r in rows}
        stations = [s for s in list_stations(client, a.status)[: a.limit] if s["id"] not in done]
        log.info("%d plantas con status=%d a procesar", len(stations), a.status)
    errors, streak = [], 0

    def save():
        ok = sum(1 for r in rows if not r["motivo_fallo"])
        sin_datos = sum(1 for r in rows if r["primer_dia_con_datos"] is None)
        summary = [("horas", ", ".join(a.hours)), ("plantas procesadas", len(rows)), ("plantas OK", ok),
                   ("plantas con fallo", len(rows) - ok), ("plantas sin generación", sin_datos),
                   ("plantas con error (esta ejecución)", len(errors)),
                   ("duración última ejecución (s)", round(time.monotonic() - t0))]
        try:
            to_excel(out, rows, summary, errors)
        except PermissionError:  # Excel lo tiene abierto: se reintenta en el siguiente guardado
            log.warning("No se pudo escribir %s (¿abierto en Excel?)", out)
        return summary

    for i, st in enumerate(stations, 1):
        try:
            rows.append(process(client, st, a.hours, a.max_dias))
            streak = 0
        except Exception as e:
            errors.append({"sid": st["id"], "nombre": st["name"], "error": repr(e)})
            log.warning("planta %s: %r", st["id"], e)
            streak += 1
            if streak >= 5:
                log.error("5 errores seguidos: detengo la ejecución")
                break
        if i % 10 == 0:
            save()
            log.info("%d/%d (guardado)", i, len(stations))

    for k, v in save():
        log.info("%s: %s", k, v)
    log.info("Excel: %s", out.resolve())


if __name__ == "__main__":
    main()
