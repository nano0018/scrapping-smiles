"""Login híbrido: Playwright hace el login y capturamos el header `authorization` de la primera llamada a la API."""
import json

from playwright.sync_api import sync_playwright

from . import config


def load_token() -> str | None:
    if config.AUTH_FILE.exists():
        return json.loads(config.AUTH_FILE.read_text("utf-8"))["token"]


def login() -> str:
    """Abre el navegador, hace login y guarda el token en .auth/. Sin credenciales en .env, login manual."""
    token: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        # ponytail: `authorization` también viaja en llamadas pre-login si hubiera token viejo; aquí el contexto es nuevo.
        page.on("request", lambda r: token.append(r.headers["authorization"])
                if "authorization" in r.headers and config.BASE_URL in r.url and not token else None)
        page.goto(config.LOGIN_URL)
        if config.USER and config.PASSWORD:
            try:  # selectores genéricos; si fallan, el usuario completa el login a mano
                page.locator("input[type=password]").first.fill(config.PASSWORD)
                page.locator("input:not([type=password]):not([type=checkbox])").first.fill(config.USER)
                page.keyboard.press("Enter")
            except Exception:
                print("No pude rellenar el formulario; inicia sesión a mano en el navegador.")
        else:
            print("Sin credenciales en .env; inicia sesión a mano en el navegador.")
        page.wait_for_url("**/website/**", timeout=0)
        for _ in range(120):  # hasta ~60 s a que salga la primera llamada autenticada
            if token:
                break
            page.wait_for_timeout(500)
        browser.close()
    if not token:
        raise RuntimeError("No se capturó el token de autorización.")
    config.AUTH_FILE.parent.mkdir(exist_ok=True)
    config.AUTH_FILE.write_text(json.dumps({"token": token[0]}), "utf-8")
    return token[0]
