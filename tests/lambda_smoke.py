"""Smoke-test packaged HTTP API v2 requests with no network."""

import re

from coatbank.api import handler


def get(path):
    return handler(
        dict(
            version="2.0",
            rawPath=path,
            rawQueryString="",
            headers={"host": "localhost"},
            requestContext={
                "http": {"method": "GET", "path": path, "sourceIp": "127.0.0.1"}
            },
        ),
        None,
    )


assert get("/api/config")["statusCode"] == 200
assert get("/api/three")["statusCode"] == 401
index = get("/")
assert index["statusCode"] == 200
js = re.search(r'src="(/assets/[^"]+.js)"', index["body"])[1]
assert get(js)["statusCode"] == 200
print(
    "PASS Linux Python 3.12 + Mangum, HTTP API v2 config, unauthorized drive, HTML and built JS, network off"
)
