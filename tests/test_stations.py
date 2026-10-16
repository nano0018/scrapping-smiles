import json
from pathlib import Path

from hoymiles_scraper.endpoints.stations import list_stations

SAMPLE = json.loads((Path(__file__).parents[1] / "recon/samples/monitor_api_0_ng_station_flsw_2.json").read_text("utf-8"))["response"]["data"]


class Fake:
    """Sirve el sample en 2 páginas simuladas: total=25, página de 20 + página de 5."""
    def post(self, path, payload):
        n = 20 if payload["page"] == 1 else 5
        return {"total": 25, "list": SAMPLE["list"][:n]}


def test_paginates_until_total():
    assert len(list_stations(Fake())) == 25
