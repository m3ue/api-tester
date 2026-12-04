"""
Parity cache source: deterministic downloadable files for backend testing.

m3u-editor's cached content download (``DownloadCachedContentFile``) is checked against its
Rust worker port by downloading the same sources into two database copies (and two cache
directories) and comparing the rows and files. This module answers ``GET
/parity/cache/{kind}/{name}`` with the shapes a download must handle:

- ``file``: the file, with a Content-Length (``chunked``: without one, in pieces).
- ``redirect-{n}``: ``n`` redirects before the file, alternating absolute and relative
  ``Location`` headers (``n`` over the editor's limit of 5 fails the download).
- ``private``: a redirect to a link-local address, which the private network guard refuses.
- ``scheme``: a redirect to ``file:///etc/passwd``.
- ``hls``: an HLS manifest, which can't be cached as one file.
- ``empty``: a 200 with no body.
- ``missing``: a 404; ``unavailable``: a 503 every time (retried, then failed).
- ``agent``: the file only for the ``Parity Agent/1.0`` User-Agent (403 otherwise).

File contents are derived from the name (no randomness), and sizes cross the 1 MiB progress
threshold.
"""

from __future__ import annotations

import hashlib

from fastapi import Request
from fastapi.responses import Response, StreamingResponse

USER_AGENT = "Parity Agent/1.0"
_SIZES = {
    "movie.mp4": 3 * 1024 * 1024 + 517,
    "episode.mkv": 1024 * 1024 + 3,
    "clip.ts": 4099,
}


def content(name: str) -> bytes:
    """A file's bytes: its name's digest repeated to the file's size."""
    size = _SIZES.get(name, 2048)
    block = hashlib.sha256(name.encode()).digest()
    return (block * (size // len(block) + 1))[:size]


def respond(kind: str, name: str, request: Request) -> Response:
    if kind.startswith("redirect-"):
        hops = int(kind.removeprefix("redirect-") or 0)
        if hops <= 0:
            return _file(name)
        target = f"/parity/cache/redirect-{hops - 1}/{name}"
        # Odd hops send an absolute URL, even ones a relative path
        location = (
            str(request.base_url).rstrip("/") + target
            if hops % 2
            else f"../redirect-{hops - 1}/{name}"
        )
        return Response(status_code=302, headers={"Location": location})

    if kind == "file":
        return _file(name)
    if kind == "chunked":
        body = content(name)

        async def pieces():
            for start in range(0, len(body), 300_000):
                yield body[start : start + 300_000]

        return StreamingResponse(pieces(), media_type="video/mp4")
    if kind == "private":
        return Response(
            status_code=302,
            headers={"Location": "http://169.254.169.254/latest/meta-data"},
        )
    if kind == "scheme":
        return Response(status_code=302, headers={"Location": "file:///etc/passwd"})
    if kind == "hls":
        return Response(
            "#EXTM3U\n#EXT-X-VERSION:3\n", media_type="application/vnd.apple.mpegurl"
        )
    if kind == "empty":
        return Response(b"", media_type="video/mp4")
    if kind == "missing":
        return Response("not here", status_code=404, media_type="text/plain")
    if kind == "unavailable":
        return Response("try later", status_code=503, media_type="text/plain")
    if kind == "agent":
        if request.headers.get("user-agent") != USER_AGENT:
            return Response("wrong agent", status_code=403, media_type="text/plain")
        return _file(name)
    return Response("unknown kind", status_code=404, media_type="text/plain")


def _file(name: str) -> Response:
    return Response(content(name), media_type="video/mp4")
