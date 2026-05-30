from __future__ import annotations

import hashlib
import http.cookiejar
import json
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

BASE_URL = "https://www.greenalp.com/realtimetracker"
POSITION_URL = BASE_URL + "/CurrentPosition.php?action=updatePos&changedafter={changed_after}"
LOGIN_URL = BASE_URL + "/index.php?page=login"
LOGIN_POST_URL = BASE_URL + "/authenticate.php"


class GreenAlpError(RuntimeError):
    pass


@dataclass(slots=True)
class GreenAlpLocation:
    latitude: float
    longitude: float
    gps_accuracy: int
    source_accuracy: Any = None
    speed: Any = None
    server_time: Any = None

    def as_mqtt_payload(self) -> str:
        payload = {
            "latitude": self.latitude,
            "longitude": self.longitude,
            "gps_accuracy": int(self.gps_accuracy),
        }
        return json.dumps(payload, separators=(",", ":"))


def extract_json_document(text: str) -> dict[str, Any]:
    decoder = json.JSONDecoder()
    marker = re.search(r'\{\s*"loggedIn"\s*:', text)
    if marker:
        try:
            document, _ = decoder.raw_decode(text[marker.start() :])
        except json.JSONDecodeError as exc:
            raise GreenAlpError(f"Could not parse GreenAlp JSON: {exc}") from exc
        return document

    for match in re.finditer(r"\{", text):
        try:
            document, _ = decoder.raw_decode(text[match.start() :])
        except json.JSONDecodeError:
            continue
        if isinstance(document, dict) and "loggedIn" in document:
            return document

    if "loginForm" in text or "loginwidget_password" in text:
        raise GreenAlpError(
            "Response does not contain GreenAlp position JSON; GreenAlp returned the login page."
        )
    raise GreenAlpError("Response does not contain GreenAlp position JSON.")


def latest_location(data: dict[str, Any], gps_accuracy: int) -> GreenAlpLocation:
    if not data.get("loggedIn"):
        raise GreenAlpError("GreenAlp returned loggedIn=false.")

    users = data.get("userdata") or []
    if not users:
        raise GreenAlpError("GreenAlp response does not contain userdata.")

    user = users[0]
    point = user.get("lastposition")
    if not point:
        trackpoints = user.get("trackpoints") or []
        if not trackpoints:
            raise GreenAlpError("GreenAlp response does not contain a position.")
        point = trackpoints[-1]

    lat = point.get("lat")
    lon = point.get("lon")
    if lat is None or lon is None:
        raise GreenAlpError("GreenAlp position has no lat/lon.")

    return GreenAlpLocation(
        latitude=float(lat),
        longitude=float(lon),
        gps_accuracy=int(gps_accuracy),
        source_accuracy=point.get("acc"),
        speed=point.get("speed"),
        server_time=point.get("serverTime"),
    )


def _parse_cookie_header(cookie_header: str) -> dict[str, str]:
    cookies = {}
    for item in cookie_header.split(";"):
        if "=" not in item:
            continue
        name, value = item.strip().split("=", 1)
        cookies[name] = value
    return cookies


def _opener_with_cookies(cookie_header: str):
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    if cookie_header:
        for name, value in _parse_cookie_header(cookie_header).items():
            jar.set_cookie(
                http.cookiejar.Cookie(
                    version=0,
                    name=name,
                    value=value,
                    port=None,
                    port_specified=False,
                    domain="www.greenalp.com",
                    domain_specified=True,
                    domain_initial_dot=False,
                    path="/",
                    path_specified=True,
                    secure=True,
                    expires=None,
                    discard=True,
                    comment=None,
                    comment_url=None,
                    rest={},
                    rfc2109=False,
                )
            )
    return opener, jar


def _extract_login_challenge(html: str) -> str:
    match = re.search(r'name=["\']challenge["\'][^>]*value=["\']([^"\']+)', html)
    if not match:
        match = re.search(r'value=["\']([^"\']+)["\'][^>]*name=["\']challenge["\']', html)
    if not match:
        raise GreenAlpError("Could not find GreenAlp login challenge.")
    return match.group(1)


def _request_response(opener, changed_after: str) -> str:
    request = urllib.request.Request(
        POSITION_URL.format(changed_after=urllib.parse.quote(str(changed_after))),
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:151.0) Gecko/20100101 Firefox/151.0",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": BASE_URL + "/index.php?fs=1",
        },
    )
    with opener.open(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="replace")


def login(username: str, password: str) -> str:
    opener, jar = _opener_with_cookies("cookieconsent_dismissed=yes")
    with opener.open(LOGIN_URL, timeout=30) as response:
        html = response.read().decode("utf-8", errors="replace")

    challenge = _extract_login_challenge(html)
    password_md5 = hashlib.md5(password.encode("utf-8")).hexdigest()
    response_md5 = hashlib.md5((challenge + password_md5).encode("utf-8")).hexdigest()
    post_data = urllib.parse.urlencode(
        {
            "username": username,
            "challenge": challenge,
            "response": response_md5,
            "rememberme": "true",
            "clientversion": "web",
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        LOGIN_POST_URL,
        data=post_data,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:151.0) Gecko/20100101 Firefox/151.0",
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": LOGIN_URL,
        },
    )
    with opener.open(request, timeout=30) as response:
        response.read()

    for cookie in jar:
        if cookie.name == "PHPSESSID":
            return cookie.value
    raise GreenAlpError("Login did not return PHPSESSID.")


class GreenAlpClient:
    def __init__(
        self,
        phpsessid: str,
        username: str,
        password: str,
        changed_after: str,
        refresh_session_after: int,
        gps_accuracy: int,
    ) -> None:
        self.phpsessid = phpsessid
        self.username = username
        self.password = password
        self.changed_after = changed_after
        self.refresh_session_after = int(refresh_session_after)
        self.gps_accuracy = int(gps_accuracy)
        self.session_refreshed_at = 0

    def fetch_location(self) -> GreenAlpLocation:
        if self._session_should_refresh():
            self.refresh_session()

        try:
            data = self._request_json()
        except Exception as first_error:
            if not self.username or not self.password:
                raise GreenAlpError(
                    "GreenAlp session failed and username/password are not set."
                ) from first_error
            self.refresh_session()
            data = self._request_json()

        return latest_location(data, self.gps_accuracy)

    def refresh_session(self) -> None:
        if not self.username or not self.password:
            return
        self.phpsessid = login(self.username, self.password)
        self.session_refreshed_at = int(time.time())

    def _session_should_refresh(self) -> bool:
        if not self.refresh_session_after or not self.username or not self.password:
            return False
        if not self.phpsessid:
            return True
        refreshed_at = self.session_refreshed_at
        return refreshed_at == 0 or int(time.time()) - refreshed_at >= self.refresh_session_after

    def _request_json(self) -> dict[str, Any]:
        cookie = "cookieconsent_dismissed=yes"
        if self.phpsessid:
            cookie = f"{cookie}; PHPSESSID={self.phpsessid}"
        opener, _ = _opener_with_cookies(cookie)
        return extract_json_document(_request_response(opener, self.changed_after))
