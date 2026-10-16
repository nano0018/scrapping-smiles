def check_devices(tree: list[dict]) -> list[dict]:
    """Aplana select_device_of_tree (DTU + hijos) a filas {sn, firmware, alarma_normal}."""
    rows = []
    for dev in tree:
        for d in [dev, *dev.get("children", [])]:
            rows.append({"sn": d["sn"], "firmware": d.get("soft_ver"), "alarma_normal": not d["warn_data"].get("warn", True)})
    return rows


DEAD_W = 2.0  # los módulos "a 0" reportan 0.2-0.9 W de consumo en espera


def check_modules(powers: dict[str, float], station_w: float, sum_tol: float = 0.02) -> list[str]:
    """Devuelve la lista de fallos (vacía = OK).
    Fallo si más de un módulo está a 0 (< DEAD_W), sean o no iguales. La potencia de planta debe cuadrar
    con la suma de módulos."""
    # ponytail: DEAD_W y sum_tol fijos, calibrar con más plantas. Un solo módulo a 0 se tolera (regla del usuario).
    if not powers:
        return ["sin datos de módulos"]
    dead = [k for k, p in powers.items() if p < DEAD_W]
    fails = []
    if len(dead) > 1:
        fails.append(f"{len(dead)} de {len(powers)} módulos a 0: " + ", ".join(dead))
    total = sum(powers.values())
    if abs(total - station_w) > max(sum_tol * max(total, station_w), DEAD_W):
        fails.append(f"potencia planta {station_w:.1f} W != suma módulos {total:.1f} W")
    return fails
