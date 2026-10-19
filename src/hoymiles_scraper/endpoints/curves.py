"""Curvas de potencia del día (protobuf). Valores a una hora dada, p.ej. '11:05'."""
import struct

from ..client import Client
from ..protobuf import get, parse


def station_power_w(client: Client, sid: int, date: str, hhmm: str) -> float:
    d = client.post("/pvm-data/api/0/station/data/count_playback_power_by_day",
                    {"sid": sid, "date": date, "pb_ver": 1}, raw=True)
    return station_power_from(d, hhmm)


def station_power_from(raw: bytes, hhmm: str) -> float:
    f = parse(raw)
    labels = [x.decode() for x in get(f, 2)]
    vals = struct.unpack(f"<{len(labels)}f", get(f, 3)[0])
    return vals[labels.index(hhmm)]


def modules_power_w(client: Client, sid: int, date: str, hhmm: str) -> dict[str, float]:
    d = client.post("/pvm-data/api/0/module/data/down_module_day_data",
                    {"sid": sid, "date": date, "pb_ver": 1}, raw=True)
    return modules_power_from(d, hhmm)


def modules_power_from(raw: bytes, hhmm: str) -> dict[str, float]:
    """{'<micro_id>:<puerto>': W} en la muestra `hhmm`.
    Como la UI, solo entran los micros con muestra a esa hora (cada micro trae su propia lista de horas;
    un micro retirado o que dejó de reportar no aparece). Si ninguno la tiene -> ValueError."""
    out = {}
    for micro in get(parse(raw), 3):
        m = parse(micro)
        mid, body = get(m, 1)[0], parse(get(m, 2)[0])
        labels = [x.decode() for x in get(body, 2)]
        if hhmm not in labels:
            continue
        i = labels.index(hhmm)
        for port_msg in get(body, 4):
            p = parse(port_msg)
            samples = get(parse(get(p, 2)[0]), 1)
            if i >= len(samples):  # el puerto dejó de reportar antes (lista más corta que las etiquetas)
                continue
            sample = parse(samples[i])
            out[f"{mid}:{get(p, 1)[0]}"] = round((get(sample, 3) or [0.0])[0], 1)  # protobuf omite los 0
    if not out:
        raise ValueError(f"sin muestra a las {hhmm}")
    return out


def station_curve(raw: bytes) -> dict[str, float]:
    """Curva completa de la planta: {'HH:MM': W}."""
    f = parse(raw)
    labels = [x.decode() for x in get(f, 2)]
    return dict(zip(labels, (round(v, 1) for v in struct.unpack(f"<{len(labels)}f", get(f, 3)[0]))))


def modules_curve(raw: bytes) -> dict:
    """Datos completos por módulo: {'micro:puerto': {'HH:MM': {'v': V, 'i': A, 'p': W}}}."""
    out = {}
    for micro in get(parse(raw), 3):
        m = parse(micro)
        mid, body = get(m, 1)[0], parse(get(m, 2)[0])
        labels = [x.decode() for x in get(body, 2)]
        for port_msg in get(body, 4):
            p = parse(port_msg)
            samples = [parse(s) for s in get(parse(get(p, 2)[0]), 1)]
            out[f"{mid}:{get(p, 1)[0]}"] = {
                h: {k: round((get(s, n) or [0.0])[0], 2) for k, n in (("v", 1), ("i", 2), ("p", 3))}
                for h, s in zip(labels, samples)}
    return out
