"""Llama a los endpoints del histograma con el Client y guarda las respuestas en recon/samples/probe_*.json."""
import json
import sys
from pathlib import Path

from hoymiles_scraper.client import Client

sid = int(sys.argv[1]) if len(sys.argv) > 1 else 12406770
date = sys.argv[2] if len(sys.argv) > 2 else "2026-10-16"
calls = {
    "power_by_day": ("/pvm-data/api/0/station/data/count_playback_power_by_day", {"sid": sid, "date": date, "pb_ver": 1}),
    "module_day": ("/pvm-data/api/0/module/data/down_module_day_data", {"sid": sid, "date": date, "pb_ver": 1}),
    "micro_power": ("/pvm-data/api/0/micro/data/count_by_day",
                    {"sid": sid, "date": date, "mi_list": [30455720, 30455710], "quota": ["MI_POWER"], "pb_ver": 1}),
}
c = Client()
for name, (path, payload) in calls.items():
    try:
        data = c.post(path, payload)
    except Exception as e:
        data = {"error": str(e)}
    out = Path(__file__).parent / "samples" / f"probe_{name}.json"
    out.write_text(json.dumps({"path": path, "payload": payload, "data": data}, ensure_ascii=False, indent=1), "utf-8")
    print(name, "->", out.name, len(json.dumps(data)), "bytes")
