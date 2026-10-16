import time

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from . import auth, config


class Retryable(Exception):
    pass


class Client:
    def __init__(self):
        self.token = auth.load_token() or auth.login()
        self.http = httpx.Client(base_url=config.BASE_URL, timeout=30)
        self._last = 0.0

    def _headers(self):
        return {"authorization": self.token, "language": "en-us",
                "Origin": "https://global.hoymiles.com", "Referer": "https://global.hoymiles.com/"}

    @retry(retry=retry_if_exception_type(Retryable), stop=stop_after_attempt(5),
           wait=wait_exponential(multiplier=2, max=60), reraise=True)
    def post(self, path: str, payload: dict | None = None, raw: bool = False):
        wait = self._last + 1 / config.REQUESTS_PER_SECOND - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()
        try:
            r = self.http.post(path, json=payload or {}, headers=self._headers())
        except httpx.TransportError as e:
            raise Retryable(str(e)) from e
        if r.status_code == 401:  # token caducado: relogin una vez y reintentar
            self.token = auth.login()
            raise Retryable("401")
        if r.status_code == 429 or r.status_code >= 500:
            raise Retryable(str(r.status_code))
        r.raise_for_status()
        if raw:  # endpoints pvm-data de curvas: protobuf
            return r.content
        body = r.json()
        if body.get("status") != "0":
            raise RuntimeError(f"{path}: {body.get('status')} {body.get('message')}")
        return body["data"]
