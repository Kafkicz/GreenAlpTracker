#!/usr/bin/env python3
import argparse
import hashlib
import http.cookiejar
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path


BASE_URL = "https://www.greenalp.com/realtimetracker"
POSITION_URL = BASE_URL + "/CurrentPosition.php?action=updatePos&changedafter={changed_after}"
LOGIN_URL = BASE_URL + "/index.php?page=login"
LOGIN_POST_URL = BASE_URL + "/authenticate.php"
DEFAULT_STATE_FILE = "/config/greenalp_session.json"


class GreenAlpError(RuntimeError):
    pass


def extract_json_document(text):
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


def latest_location(data):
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

    return {
        "latitude": float(lat),
        "longitude": float(lon),
        "source_accuracy": point.get("acc"),
        "speed": point.get("speed"),
        "server_time": point.get("serverTime"),
    }


def build_mqtt_payload(location, gps_accuracy):
    payload = {
        "latitude": location["latitude"],
        "longitude": location["longitude"],
        "gps_accuracy": int(gps_accuracy),
    }
    return json.dumps(payload, separators=(",", ":"))


def load_state(path):
    state_path = Path(path)
    if not state_path.exists():
        return {}
    return json.loads(state_path.read_text(encoding="utf-8"))


def save_state(path, state):
    state_path = Path(path)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    try:
        state_path.chmod(0o600)
    except OSError:
        pass


def parse_cookie_header(cookie_header):
    cookies = {}
    for item in cookie_header.split(";"):
        if "=" not in item:
            continue
        name, value = item.strip().split("=", 1)
        cookies[name] = value
    return cookies


def cookie_header_from_state(state):
    phpsessid = state.get("phpsessid") or os.environ.get("GREENALP_PHPSESSID")
    if not phpsessid:
        return os.environ.get("GREENALP_COOKIE", "")
    return f"cookieconsent_dismissed=yes; PHPSESSID={phpsessid}"


def opener_with_cookies(cookie_header):
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    if cookie_header:
        for name, value in parse_cookie_header(cookie_header).items():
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


def request_response(opener, changed_after):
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


def request_json(opener, changed_after):
    return extract_json_document(request_response(opener, changed_after))


def extract_login_challenge(html):
    match = re.search(r'name=["\']challenge["\'][^>]*value=["\']([^"\']+)', html)
    if not match:
        match = re.search(r'value=["\']([^"\']+)["\'][^>]*name=["\']challenge["\']', html)
    if not match:
        raise GreenAlpError("Could not find GreenAlp login challenge.")
    return match.group(1)


def login(username, password):
    opener, jar = opener_with_cookies("cookieconsent_dismissed=yes")
    with opener.open(LOGIN_URL, timeout=30) as response:
        html = response.read().decode("utf-8", errors="replace")

    challenge = extract_login_challenge(html)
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

    phpsessid = None
    for cookie in jar:
        if cookie.name == "PHPSESSID":
            phpsessid = cookie.value
            break
    if not phpsessid:
        raise GreenAlpError("Login did not return PHPSESSID.")

    return phpsessid


def session_should_refresh(state, refresh_after_seconds):
    if not refresh_after_seconds:
        return False
    refreshed_at = int(state.get("session_refreshed_at") or 0)
    return refreshed_at == 0 or int(time.time()) - refreshed_at >= refresh_after_seconds


def refresh_session(state_file, state, username, password):
    if not username or not password:
        return state
    phpsessid = login(username, password)
    state["phpsessid"] = phpsessid
    state["session_refreshed_at"] = int(time.time())
    save_state(state_file, state)
    return state


def fetch_with_session(state_file, changed_after, username, password, refresh_after_seconds=0):
    return extract_json_document(
        fetch_response_with_session(
            state_file, changed_after, username, password, refresh_after_seconds
        )
    )


def fetch_response_with_session(state_file, changed_after, username, password, refresh_after_seconds=0):
    state = load_state(state_file)
    if session_should_refresh(state, refresh_after_seconds):
        state = refresh_session(state_file, state, username, password)

    opener, _ = opener_with_cookies(cookie_header_from_state(state))

    try:
        return request_response(opener, changed_after)
    except Exception as first_error:
        if not username or not password:
            raise GreenAlpError(
                "GreenAlp session failed and GREENALP_USERNAME/GREENALP_PASSWORD are not set."
            ) from first_error

    state = refresh_session(state_file, state, username, password)
    opener, _ = opener_with_cookies(cookie_header_from_state(state))
    return request_response(opener, changed_after)


def publish_mqtt(payload, args):
    command = [
        args.mosquitto_pub,
        "-h",
        args.mqtt_host,
        "-t",
        args.mqtt_topic,
        "-m",
        payload,
    ]
    if args.mqtt_port:
        command.extend(["-p", str(args.mqtt_port)])
    if args.mqtt_user:
        command.extend(["-u", args.mqtt_user])
    if args.mqtt_password:
        command.extend(["-P", args.mqtt_password])

    if args.dry_run:
        print(payload)
        return

    subprocess.run(command, check=True)


def print_inspection(response_body, payload):
    print("GreenAlp response:")
    print(response_body)
    print()
    print("MQTT payload:")
    print(payload)


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Publish GreenAlp position to MQTT.")
    parser.add_argument("--state-file", default=os.environ.get("GREENALP_STATE_FILE", DEFAULT_STATE_FILE))
    parser.add_argument("--changed-after", default=os.environ.get("GREENALP_CHANGED_AFTER", "0"))
    parser.add_argument(
        "--refresh-session-after",
        type=int,
        default=int(os.environ.get("GREENALP_REFRESH_SESSION_AFTER", "21600")),
        help="Refresh PHPSESSID before fetch when username/password are set. 0 disables proactive refresh.",
    )
    parser.add_argument("--gps-accuracy", type=int, default=int(os.environ.get("GREENALP_GPS_ACCURACY", "10")))
    parser.add_argument("--mqtt-host", default=os.environ.get("MQTT_HOST", "localhost"))
    parser.add_argument("--mqtt-port", default=os.environ.get("MQTT_PORT"))
    parser.add_argument("--mqtt-topic", default=os.environ.get("MQTT_TOPIC", "greenalp/agnes/location"))
    parser.add_argument("--mqtt-user", default=os.environ.get("MQTT_USER", "admin"))
    parser.add_argument("--mqtt-password", default=os.environ.get("MQTT_PASSWORD", ""))
    parser.add_argument("--mosquitto-pub", default=os.environ.get("MOSQUITTO_PUB", "mosquitto_pub"))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--inspect",
        action="store_true",
        help="Print the raw GreenAlp response and MQTT payload without publishing.",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    username = os.environ.get("GREENALP_USERNAME")
    password = os.environ.get("GREENALP_PASSWORD")

    if args.inspect:
        response_body = fetch_response_with_session(
            args.state_file,
            args.changed_after,
            username,
            password,
            args.refresh_session_after,
        )
        data = extract_json_document(response_body)
        location = latest_location(data)
        payload = build_mqtt_payload(location, args.gps_accuracy)
        print_inspection(response_body, payload)
        return

    data = fetch_with_session(
        args.state_file,
        args.changed_after,
        username,
        password,
        args.refresh_session_after,
    )
    location = latest_location(data)
    payload = build_mqtt_payload(location, args.gps_accuracy)
    publish_mqtt(payload, args)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"greenalp_to_mqtt: {exc}", file=sys.stderr)
        sys.exit(1)
