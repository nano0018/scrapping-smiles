from pathlib import Path
import json

from hoymiles_scraper.main import process

S = Path(__file__).parents[1] / "recon/samples"
TREE = json.loads((S / "pvm_api_0_station_select_device_of_tree_1.json").read_text("utf-8"))["response"]["data"]


class Fake:
    def post(self, path, payload=None, raw=False):
        if "select_device_of_tree" in path:
            return TREE
        return (S / ("power_by_day.bin" if "playback_power" in path else "module_day.bin")).read_bytes()


def test_process_example_plant():
    row = process(Fake(), {"id": 12406770, "name": "46619231"}, "2026-10-16", ["11:05", "03:00"])
    assert row["alarma_dispositivos_ok"] and row["firmware_dtu"] == "V00.06.17"
    assert row["planta_kW_11:05"] == 1.12 and row["modulos_W_11:05"].count("|") == 3
    assert "03:00: sin dato" in row["motivo_fallo"] and not row["modulos_ok"]
