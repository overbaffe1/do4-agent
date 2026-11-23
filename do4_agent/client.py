"""Moodle HTTP client with explicit POST support. Credentials stay in memory."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests

ORIGIN = "https://do4.pskgu.ru"
HOST = "do4.pskgu.ru"


class MoodleError(RuntimeError):
    pass


def validate_url(url: str) -> str:
    p = urlsplit(urljoin(ORIGIN + "/", url))
    if (
        p.scheme != "https"
        or p.hostname != HOST
        or p.username is not None
        or p.password is not None
    ):
        raise MoodleError(
            "Разрешены только HTTPS-адреса do4.pskgu.ru; внешние ссылки открывайте отдельно."
        )
    try:
        if p.port not in (None, 443):
            raise MoodleError("Нестандартный порт запрещён.")
    except ValueError as exc:
        raise MoodleError("Некорректный порт.") from exc
    return p.geturl()


def parse_cookie(raw: str) -> dict[str, str]:
    """Accept a local Cookie header or 'Cookie: ...'; extract only Moodle cookies."""
    raw = raw.strip()
    if raw.lower().startswith("cookie:"):
        raw = raw[7:].strip()
    # Reject headers, multiline input and control characters, including header injection.
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise MoodleError("Файл cookie должен содержать одну строку Cookie без переносов.")
    cookies = {}
    for item in raw.split(";"):
        key, sep, value = item.strip().partition("=")
        if sep and key in ("MoodleSession", "MOODLEID1_") and value:
            if re.search(r"[\s;\"\\]", value):
                raise MoodleError("Некорректный формат cookie.")
            cookies[key] = value
    if not cookies.get("MoodleSession"):
        raise MoodleError("В локальном файле не найдена MoodleSession. Обновите сессию вручную.")
    return cookies


class MoodleClient:
    def __init__(self, cookie_file: Path, timeout: float = 45.0):
        try:
            text = cookie_file.expanduser().read_text(encoding="utf-8-sig")
        except OSError as exc:
            raise MoodleError(f"Не удалось прочитать локальный файл cookie: {cookie_file}") from exc
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": "do4-agent/2.0 (student-controlled educational tool)"}
        )
        for name, value in parse_cookie(text).items():
            self.session.cookies.set(name, value, domain=HOST, path="/", secure=True)
        self.timeout = timeout

    def get(self, url: str, *, stream: bool = False) -> requests.Response:
        current = validate_url(url)
        for _ in range(6):
            p = urlsplit(current)
            if p.path.startswith("/login/"):
                raise MoodleError(
                    "Сессия Moodle истекла: самостоятельно обновите локальный файл cookie."
                )
            try:
                response = self.session.get(
                    current, timeout=self.timeout, allow_redirects=False, stream=stream
                )
            except requests.RequestException as exc:
                raise MoodleError(f"Ошибка сети Moodle: {type(exc).__name__}") from exc
            if response.is_redirect or response.is_permanent_redirect:
                location = response.headers.get("Location")
                response.close()
                if not location:
                    raise MoodleError("Редирект без адреса.")
                current = validate_url(urljoin(current, location))
                continue
            if response.status_code in (401, 403):
                response.close()
                raise MoodleError("Доступ запрещён. Проверьте вход и права на этот элемент.")
            if response.status_code >= 400:
                code = response.status_code
                response.close()
                raise MoodleError(f"Moodle вернул HTTP {code}.")
            return response
        raise MoodleError("Слишком много перенаправлений Moodle.")

    def post(self, url: str, data: dict, *, referer: str) -> requests.Response:
        """Send exactly one POST. Never retry; only follow 302/303 with a GET."""
        target = validate_url(url)
        source = validate_url(referer)
        try:
            response = self.session.post(
                target,
                data=data,
                headers={"Referer": source},
                timeout=self.timeout,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise MoodleError(
                "POST завершился сетевой ошибкой. Результат неизвестен; "
                "проверьте Moodle, прежде чем повторять."
            ) from exc
        if response.status_code in (302, 303):
            location = response.headers.get("Location")
            response.close()
            if not location:
                raise MoodleError(
                    "После POST получен редирект без адреса; проверьте состояние Moodle."
                )
            try:
                return self.get(validate_url(urljoin(target, location)))
            except MoodleError as exc:
                raise MoodleError(
                    "POST мог выполниться, но подтверждение не получено. "
                    "Проверьте Moodle перед повтором."
                ) from exc
        if 300 <= response.status_code < 400:
            response.close()
            raise MoodleError(
                "Неоднозначное перенаправление после POST. Проверьте состояние Moodle."
            )
        if response.status_code >= 400:
            status = response.status_code
            response.close()
            raise MoodleError(
                f"После POST получен HTTP {status}; проверьте состояние Moodle перед повтором."
            )
        return response
