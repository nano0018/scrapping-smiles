"""Fase 1: captura las peticiones a neapi.hoymiles.com mientras el usuario navega a mano."""
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HOST = "neapi.hoymiles.com"
OUT = Path(__file__).parent
SAMPLES = OUT / "samples"
SAMPLES.mkdir(exist_ok=True)
SID = sys.argv[1] if len(sys.argv) > 1 else "12406770"
seen: dict[str, int] = {}


def on_response(resp):
    if HOST not in resp.url:
        return
    name = re.sub(r"\W+", "_", resp.url.split(HOST)[1].split("?")[0]).strip("_")
    seen[name] = n = seen.get(name, 0) + 1
    try:
        body = resp.json()
    except Exception:
        # cuerpo no disponible (navegación en curso), binario o no-JSON: guardamos solo metadatos
        body = None
    req = resp.request
    # Sin headers de auth: el token vive en el HAR (ignorado por git).
    sample = {"url": resp.url, "method": req.method, "status": resp.status,
              "request_body": req.post_data, "response": body}
    (SAMPLES / f"{name}_{n}.json").write_text(json.dumps(sample, ensure_ascii=False, indent=2), "utf-8")
    print(f"{req.method} {resp.status} {resp.url}")


with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    ctx = browser.new_context(record_har_path=str(OUT / "hoymiles.har"),
                              record_har_url_filter=f"**/{HOST}/**")
    try:
        page = ctx.new_page()
        page.on("response", on_response)
        page.goto("https://global.hoymiles.com/website/login")
        input("1) Inicia sesión a mano en el navegador y pulsa Enter aquí... ")
        page.goto("https://global.hoymiles.com/website/plant?status=0")
        page.wait_for_timeout(5000)  # networkidle nunca llega: la web hace polling
        input("2) Pagina/filtra si quieres. Enter para ir al layout de la planta... ")
        page.goto(f"https://global.hoymiles.com/website/plant/detail/{SID}/layout")
        page.wait_for_timeout(5000)  # networkidle nunca llega: la web hace polling
        input("3) Navega por las pestañas de la planta si quieres. Enter para terminar... ")
    finally:
        ctx.close()  # vuelca el HAR
    browser.close()
