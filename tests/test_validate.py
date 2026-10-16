import json
from pathlib import Path

from hoymiles_scraper.validate import check_devices

SAMPLES = Path(__file__).parents[1] / "recon/samples"


def test_devices_example_plant():
    tree = json.loads((SAMPLES / "pvm_api_0_station_select_device_of_tree_1.json").read_text("utf-8"))["response"]["data"]
    rows = check_devices(tree)
    assert {r["sn"] for r in rows} == {"4121A0232405", "114395101830", "114395100100"}
    assert all(r["alarma_normal"] for r in rows)
    assert next(r for r in rows if r["sn"] == "4121A0232405")["firmware"] == "V00.06.17"


def test_modules_at_1105():
    from hoymiles_scraper.endpoints.curves import modules_power_from, station_power_from
    from hoymiles_scraper.validate import check_modules

    mods = modules_power_from((SAMPLES / "module_day.bin").read_bytes(), "11:05")
    assert sorted(mods.values()) == [199.9, 301.8, 302.3, 319.3]
    station = station_power_from((SAMPLES / "power_by_day.bin").read_bytes(), "11:05")
    assert round(station / 1000, 2) == 1.12
    assert check_modules(mods, station) == []
    assert check_modules({"a": 0, "b": 0.4, "c": 300}, 300.4)  # dos módulos a 0: falla
    assert check_modules({"a": 0, "b": 300}, 300) == []  # uno solo se tolera


def test_dead_modules_case_6032580():
    from hoymiles_scraper.endpoints.curves import modules_power_from, station_power_from
    from hoymiles_scraper.validate import check_modules

    for d, hhmm, n_dead in (("2026-10-14", "12:00", 2), ("2026-10-16", "14:00", 2)):
        mods = modules_power_from((SAMPLES / f"p6032580_{d}_module.bin").read_bytes(), hhmm)
        station = station_power_from((SAMPLES / f"p6032580_{d}_power.bin").read_bytes(), hhmm)
        assert sum(p < 2 for p in mods.values()) == n_dead, mods
        assert any("a 0" in f for f in check_modules(mods, station))
    assert check_modules({"a": 0.5, "b": 0.7}, 1.2)  # todos a 0 igualmente: también falla
    assert len(mods) == 4  # como la UI: el micro retirado (sin muestra a las 14:00) no cuenta
