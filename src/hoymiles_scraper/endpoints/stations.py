from ..client import Client

PAGE_SIZE = 100  # máximo del backend


def list_stations(client: Client, type_: int = 0) -> list[dict]:
    """Plantas de /website/plant. type 0 = sin alarma (hipótesis, ver docs/endpoints.md)."""
    out, page = [], 1
    while True:
        d = client.post("/monitor/api/0/ng/station/flsw", {"type": type_, "page": page, "page_size": PAGE_SIZE})
        out += d["list"]
        if len(out) >= d["total"] or not d["list"]:
            return out
        page += 1
