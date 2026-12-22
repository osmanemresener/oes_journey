"""Kaynak sitelere nazik istek atan küçük istemci.

- Kendini açıkça tanıtır (tarayıcı taklidi yapmaz).
- İstekler arasında bekler; hata alınca sınırlı sayıda yeniden dener.
- Bot koruması olan siteleri aşmaya çalışmaz: 403 gelirse kaynak atlanır.
"""

from __future__ import annotations

import time

import requests

USER_AGENT = "albekle-prototype/0.1 (price tracking prototype)"


class FetchError(RuntimeError):
    pass


class PoliteSession:
    def __init__(self, delay: float = 1.5, timeout: float = 30.0, retries: int = 2):
        self.delay = delay
        self.timeout = timeout
        self.retries = retries
        self.requests_made = 0
        self._last = 0.0
        self._session = requests.Session()
        self._session.headers.update(
            {"User-Agent": USER_AGENT, "Accept-Language": "tr-TR,tr;q=0.9"}
        )

    def get(self, url: str, *, accept: str = "text/html") -> requests.Response:
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            wait = self.delay - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            self.requests_made += 1
            try:
                response = self._session.get(
                    url, headers={"Accept": accept}, timeout=self.timeout
                )
            except requests.RequestException as error:
                last_error = error
                time.sleep(2 * (attempt + 1))
                continue
            if response.status_code == 200:
                return response
            if response.status_code in (401, 403, 404):
                # Erişim reddi ya da olmayan sayfa: ısrar etme.
                raise FetchError(f"{response.status_code} {url}")
            last_error = FetchError(f"{response.status_code} {url}")
            time.sleep(2 * (attempt + 1))
        raise FetchError(f"istek başarısız: {url}: {last_error}")

    def get_text(self, url: str) -> str:
        response = self.get(url)
        response.encoding = "utf-8"
        return response.text

    def get_json(self, url: str):
        return self.get(url, accept="application/json").json()
