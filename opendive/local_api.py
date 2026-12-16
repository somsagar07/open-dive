"""Optional Chat Completions endpoint at an explicitly configured loopback port."""

import base64
import http.client
import io
import json
import os
import time


def port():
    value = os.environ.get("OPENDIVE_LOCAL_PORT", "")
    if (
        1 <= len(value) <= 5
        and value.isascii()
        and value.isdecimal()
        and 1 <= int(value) <= 65535
    ):
        return int(value)
    return None


def vision(name):
    return name in {
        s.strip() for s in os.environ.get("OPENDIVE_LOCAL_VISION", "").split(",")
    }


def request(number, route, payload=None):
    # http.client connects directly, without proxy discovery or redirect following.
    conn = http.client.HTTPConnection(
        "127.0.0.1", number, timeout=180 if payload else 1
    )
    try:
        headers = {"Content-Type": "application/json"}
        token = os.environ.get("OPENDIVE_LOCAL_TOKEN")
        if token:
            headers["Authorization"] = "Bearer " + token
        body = json.dumps(payload).encode() if payload else None
        conn.request("POST" if body else "GET", "/v1/" + route, body, headers)
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(
                f"Local API returned HTTP {response.status}. Check the port and model server settings."
            )
        raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("Local API response too large.")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object from the local API.")
        return data
    except (
        OSError,
        http.client.HTTPException,
        UnicodeError,
        json.JSONDecodeError,
    ) as exc:
        raise ValueError(
            "Cannot read the local API. Check Models and refresh."
        ) from exc
    finally:
        conn.close()


def catalog():
    number = port()
    if not number:
        return []
    try:
        data = request(number, "models").get("data")
    except ValueError:
        return []
    if not isinstance(data, list):
        return []
    items = {}
    for row in data:
        name = row.get("id") if isinstance(row, dict) else None
        if (
            not isinstance(name, str)
            or not 0 < len(name) <= 220
            or name.strip() != name
            or not name.isprintable()
            or "\\" in name
            or "://" in name
        ):
            continue
        items[name] = dict(
            id=f"local/{number}/{name}",
            name=name,
            provider="Local API",
            vision=vision(name),
        )
    return list(items.values())


def generate(model, prompt, image, limit):
    number = port()
    prefix = f"local/{number}/"
    if not number or not model.startswith(prefix) or not model[len(prefix) :]:
        raise ValueError("Refresh Models and select a configured local server.")
    name = model[len(prefix) :]
    content = prompt
    if image is not None:
        if not vision(name):
            raise ValueError("This local model is not configured for images.")
        buf = io.BytesIO()
        image.save(buf, "PNG")
        uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(
            "ascii"
        )
        content = [
            dict(type="text", text=prompt),
            dict(type="image_url", image_url=dict(url=uri)),
        ]
    data = dict(
        model=name,
        messages=[dict(role="user", content=content)],
        stream=False,
        temperature=0,
        max_tokens=limit,
    )
    start = time.perf_counter()
    response = request(number, "chat/completions", data)
    try:
        text = response["choices"][0]["message"]["content"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        raise ValueError(
            "No text in local API response. Check Chat Completions support."
        ) from exc
    return text, round((time.perf_counter() - start) * 1000, 1)
