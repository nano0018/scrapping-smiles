import argparse
import logging
import sys
import time
from pathlib import Path

from . import config
from .client import Client
from .endpoints.curves import modules_power_from, station_power_from
from .endpoints.stations import list_stations
from .export import to_excel
from .validate import check_devices, check_modules

HOURS = ["09:00", "11:00", "12:00", "14:00"]
DATE = "2026-10-15"
log = logging.getLogger("hoymiles")


def progress(i: int, n: int, t0: float, ok: int, fail: int, err: int):
    """Barra en una sola línea (stderr). Se limpia antes de cada log para no mezclarse."""
    eta = (time.monotonic() - t0) / i * (n - i)
    bar = "#" * (30 * i // n) + "-" * (30 - 30 * i // n)
    sys.stderr.write(f"\r[{bar}] {i}/{n} {100 * i // n}% | OK {ok} fallo {fail} error {err} | quedan ~{eta / 60:.0f} min ")
    sys.stderr.flush()


def clear_line():
    sys.stderr.write("\r" + " " * 100 + "\r")


def process(client, st: dict, date: str, hours: list[str]) -> dict:
    """Valida una planta y devuelve su fila del Excel. Los errores de red/API se propagan."""
    sid = st["id"]
    if not st.get("name"):  # sid lanzado a mano (--sid): el nombre no viene del listado
        st = {**st, "name": client.post("/pvm/api/0/station/find", {"id": sid})["name"]}
    tree = client.post("/pvm/api/0/station/select_device_of_tree", {"id": sid})
    devs = check_devices(tree)
    curve = client.post("/pvm-data/api/0/station/data/count_playback_power_by_day",
                        {"sid": sid, "date": date, "pb_ver": 1}, raw=True)
    mods = client.post("/pvm-data/api/0/module/data/down_module_day_data",
                       {"sid": sid, "date": date, "pb_ver": 1}, raw=True)
    fails = [f"dispositivo {d['sn']} con alarma" for d in devs if not d["alarma_normal"]]
    if not devs:
        fails.append("sin dispositivos")
    row = {"sid": sid, "nombre": st["name"], "enlace": config.PLANT_URL.format(sid=sid),
           "alarma_dispositivos_ok": bool(devs) and all(d["alarma_normal"] for d in devs),
           "firmware_dtu": ", ".join(str(d.get("soft_ver")) for d in tree), "modulos_ok": True}
    for h in hours:
        try:
            m, s = modules_power_from(mods, h), station_power_from(curve, h)
        except ValueError:  # etiqueta de hora ausente en la curva
            row["modulos_ok"] = False
            fails.append(f"{h}: sin dato")
            row[f"modulos_W_{h}"], row[f"planta_kW_{h}"] = None, None
            continue
        row[f"modulos_W_{h}"] = " | ".join(f"{p:g}" for _, p in sorted(m.items()))
        row[f"planta_kW_{h}"] = round(station_power_from(curve, h) / 1000, 2)
        f = check_modules(m, s)
        row["modulos_ok"] &= not f
        fails += [f"{h}: {x}" for x in f]
    row["motivo_fallo"] = "; ".join(fails)
    return row


def main():
    ap = argparse.ArgumentParser(description="Valida las plantas sin alarma de Hoymiles y exporta a Excel")
    ap.add_argument("--date", default=DATE)
    ap.add_argument("--hours", nargs="+", default=HOURS)
    ap.add_argument("--status", type=int, default=0, help="filtro de /website/plant?status=N (0 sin alarma, 7 ...)")
    ap.add_argument("--sid", type=int, nargs="+", help="procesar solo estos sid (ignora --status); salida en hoymiles_<fecha>_sid.xlsx")
    ap.add_argument("--limit", type=int, help="procesar solo las N primeras plantas (pruebas)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    t0, client = time.monotonic(), Client()
    if a.sid:
        stations = [{"id": s, "name": None} for s in a.sid]
        log.info("%d plantas indicadas a mano (--sid)", len(stations))
    else:
        stations = list_stations(client, a.status)[: a.limit]
        log.info("%d plantas con status=%d a procesar", len(stations), a.status)
    rows, errors, streak = [], [], 0
    for i, st in enumerate(stations, 1):
        try:
            rows.append(process(client, st, a.date, a.hours))
            streak = 0
        except Exception as e:  # una planta fallida no tumba la ejecución
            errors.append({"sid": st["id"], "nombre": st["name"], "error": repr(e)})
            clear_line()
            log.warning("planta %s: %r", st["id"], e)
            streak += 1
            if streak >= 5:
                clear_line()
                log.error("5 errores seguidos: detengo la ejecución")
                break
        fail = sum(1 for r in rows if r["motivo_fallo"])
        progress(i, len(stations), t0, len(rows) - fail, fail, len(errors))
    clear_line()

    ok = sum(1 for r in rows if not r["motivo_fallo"])
    summary = [("fecha", a.date), ("horas", ", ".join(a.hours)), ("plantas procesadas", len(rows)),
               ("plantas OK", ok), ("plantas con fallo", len(rows) - ok), ("plantas con error", len(errors)),
               ("duración (s)", round(time.monotonic() - t0))]
    suffix = "_sid" if a.sid else f"_status{a.status}" if a.status else ""
    out = Path(a.out or f"hoymiles_{a.date}{suffix}.xlsx")
    to_excel(out, rows, summary, errors)
    for k, v in summary:
        log.info("%s: %s", k, v)
    log.info("Excel: %s", out.resolve())


if __name__ == "__main__":
    main()
