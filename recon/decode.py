"""Convierte los .bin protobuf de recon/samples a JSON legible (mismo nombre, .json)."""
import json
from pathlib import Path

from hoymiles_scraper.endpoints.curves import modules_curve, station_curve

for b in sorted(Path(__file__).parent.glob("samples/*.bin")):
    data = (modules_curve if "module" in b.name else station_curve)(b.read_bytes())
    b.with_suffix(".json").write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    print(b.name, "->", b.with_suffix(".json").name)
