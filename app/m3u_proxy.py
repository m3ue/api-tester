"""
Parity m3u-proxy: a stateful stand-in for the m3u-proxy API M3U Editor creates streams on.

The http suite points both editors' `M3U_PROXY_HOST` at `/m3u-proxy-api` here. Every request is
logged; `GET /m3u-proxy-api/_log` returns the log since the last read (and clears it), so the
suite compares the calls each editor made. `POST /m3u-proxy-api/_reset` forgets every stream and
the log, before each server starts.

- `POST /streams` and `POST /transcode` keep a stream (id derived from its URL and kind, so both
  editors get the same ids), active with one client; the same URL again reuses it.
- `GET /streams`, `/streams/by-metadata`, `/streams/counts-by-metadata` and `/streams/{id}`
  answer from the kept streams, metadata values compared as strings (as the real proxy does).
  `GET /streams` lists every field the real proxy's does; a created stream's `listing` object
  overrides them, and its `clients` list (each overriding a default client) is what
  `GET /clients` lists for it (one connected client when absent).
- `GET /info` answers fixed server information.
- While a kept stream's URL contains `streams-fail`, `GET /streams` answers 503; with
  `clients-fail`, `GET /clients` answers 500.
- `DELETE /streams/{id}`, `/streams/by-metadata` and `/streams/oldest-by-metadata` remove them.
- `POST /streams/{id}/failover` switches a kept stream to its next source (500 for a stream
  whose URL contains `failover-refused`, 404 for an unknown one).
- A URL containing `proxy-fail` makes stream creation answer 500.
"""

from __future__ import annotations

import hashlib
import json

# Fixed creation times, one second apart, so "oldest" is deterministic
_EPOCH = "2026-12-01T14:00:{:02d}+00:00"

_streams: dict[str, dict] = {}
_log: list[dict] = []


def reset() -> None:
    _streams.clear()
    _log.clear()


def read_log() -> list[dict]:
    entries = list(_log)
    _log.clear()
    return entries


def _stringify(metadata: dict) -> dict:
    """Metadata as the real proxy keeps it (pydantic coerces values to strings)."""
    out = {}
    for key, value in (metadata or {}).items():
        if isinstance(value, bool):
            out[key] = "true" if value else "false"
        elif value is None:
            continue
        else:
            out[key] = str(value)
    return out


def _listed(stream_id: str, stream: dict) -> dict:
    return {
        "stream_id": stream_id,
        "client_count": 1,
        "metadata": stream["metadata"],
        "is_active": True,
        "created_at": stream["created_at"],
        "url": stream["url"],
        "stream_type": "Transcoding"
        if stream["metadata"].get("transcoding")
        else "Live Continuous",
    }


def _full(stream_id: str, stream: dict) -> dict:
    """A stream as the real proxy's `GET /streams` lists it."""
    failover_urls = stream["failover_urls"]
    full = {
        **_listed(stream_id, stream),
        "original_url": stream["url"],
        "current_url": stream["url"],
        "user_agent": "parity",
        "total_bytes_served": 0,
        "total_segments_served": 0,
        "error_count": 0,
        "has_failover": bool(failover_urls or stream["failover_resolver_url"]),
        "failover_urls": failover_urls,
        "failover_resolver_url": stream["failover_resolver_url"],
        "current_failover_index": 0,
        "failover_attempts": 0,
        "last_failover_time": None,
        "last_access": stream["created_at"],
        "headers": {},
    }
    del full["url"]
    full.update(stream["listing"])
    return full


def _clients(stream_id: str, stream: dict) -> list[dict]:
    default = {
        "client_id": stream_id + "-client",
        "stream_id": stream_id,
        "user_agent": "parity",
        "ip_address": "127.0.0.1",
        "username": None,
        "bytes_served": 0,
        "segments_served": 0,
        "created_at": stream["created_at"],
        "last_access": stream["created_at"],
        "is_connected": True,
    }
    return [
        {**default, "client_id": f"{stream_id}-client-{index}", **client}
        for index, client in enumerate(stream["clients"] or [{}])
    ]


def _create(body: dict, transcode: bool) -> tuple[int, object]:
    url = str(body.get("url") or "")
    if "proxy-fail" in url:
        return 500, {"detail": "upstream refused"}
    kind = (
        f"transcode|{body.get('profile') or body.get('resolver') or ''}"
        if transcode
        else "direct"
    )
    stream_id = "fake" + hashlib.md5(f"{kind}|{url}".encode()).hexdigest()[:12]
    if stream_id not in _streams:
        metadata = _stringify(body.get("metadata") or {})
        if transcode:
            metadata["transcoding"] = "true"
        _streams[stream_id] = {
            "url": url,
            "metadata": metadata,
            "created_at": _EPOCH.format(len(_streams) % 60),
            "failover_urls": list(body.get("failover_urls") or []),
            "failover_resolver_url": body.get("failover_resolver_url"),
            "listing": dict(body.get("listing") or {}),
            "clients": list(body.get("clients") or []),
        }
    return 200, {"stream_id": stream_id, "primary_url": url}


def _matches(stream: dict, field: str, value: str) -> bool:
    return str(stream["metadata"].get(field, "")) == str(value)


def respond(method: str, path: str, query: dict, body: bytes) -> tuple[int, object]:
    try:
        payload = json.loads(body) if body else None
    except ValueError:
        payload = body.decode(errors="replace")
    _log.append(
        {
            "method": method,
            "path": "/" + path,
            "query": dict(sorted(query.items())),
            "body": payload,
        }
    )

    parts = [part for part in path.split("/") if part]
    if method == "POST" and parts == ["streams"]:
        return _create(payload or {}, transcode=False)
    if method == "POST" and parts == ["transcode"]:
        return _create(payload or {}, transcode=True)
    if method == "GET" and parts in (["streams"], ["clients"]):
        marker = "streams-fail" if parts == ["streams"] else "clients-fail"
        if any(marker in stream["url"] for stream in _streams.values()):
            return (
                (503, {"detail": "Unavailable"})
                if parts == ["streams"]
                else (500, {"detail": "Broken"})
            )
    if method == "GET" and parts == ["streams"]:
        listed = [_full(stream_id, stream) for stream_id, stream in _streams.items()]
        return 200, {"streams": listed, "total": len(listed)}
    if method == "GET" and parts == ["clients"]:
        clients = [
            client
            for stream_id, stream in _streams.items()
            for client in _clients(stream_id, stream)
        ]
        return 200, {"total_clients": len(clients), "clients": clients}
    if method == "GET" and parts == ["info"]:
        return 200, {
            "version": "parity",
            "uptime_seconds": 60.0,
            "features": {"transcoding": True, "normalization": {}},
            "workers": {"0": "main", "1": "transcode"},
        }
    if method == "GET" and parts == ["streams", "by-metadata"]:
        field, value = query.get("field", ""), query.get("value", "")
        matching = [
            _listed(stream_id, stream)
            for stream_id, stream in _streams.items()
            if _matches(stream, field, value)
        ]
        return 200, {
            "filter": {"field": field, "value": value},
            "matching_streams": matching,
            "total_matching": len(matching),
            "total_clients": len(matching),
        }
    if method == "GET" and parts == ["streams", "counts-by-metadata"]:
        field = query.get("field", "")
        values = [
            value.strip()
            for value in query.get("values", "").split(",")
            if value.strip()
        ]
        counts = {value: 0 for value in values}
        for stream in _streams.values():
            current = str(stream["metadata"].get(field, ""))
            if current in counts:
                counts[current] += 1
        return 200, {"field": field, "counts": counts}
    if method == "DELETE" and parts == ["streams", "oldest-by-metadata"]:
        field, value = query.get("field", ""), query.get("value", "")
        exclude = query.get("exclude_channel_id")
        candidates = [
            stream_id
            for stream_id, stream in _streams.items()
            if _matches(stream, field, value)
            and (exclude is None or stream["metadata"].get("id") != exclude)
        ]
        if not candidates:
            return 200, {"deleted_count": 0, "message": "No matching streams"}
        oldest = min(
            candidates, key=lambda stream_id: _streams[stream_id]["created_at"]
        )
        del _streams[oldest]
        return 200, {
            "deleted_count": 1,
            "deleted_stream": oldest,
            "stream_age_seconds": 60,
        }
    if method == "DELETE" and parts == ["streams", "by-metadata"]:
        field, value = query.get("field", ""), query.get("value", "")
        exclude = query.get("exclude_channel_id")
        deleted = [
            stream_id
            for stream_id, stream in _streams.items()
            if _matches(stream, field, value)
            and (exclude is None or stream["metadata"].get("id") != exclude)
        ]
        for stream_id in deleted:
            del _streams[stream_id]
        return 200, {
            "deleted_count": len(deleted),
            "deleted_streams": deleted,
            "message": "Streams stopped",
        }
    if (
        method == "POST"
        and len(parts) == 3
        and parts[0] == "streams"
        and parts[2] == "failover"
    ):
        stream = _streams.get(parts[1])
        if stream is None:
            return 404, {"detail": "Stream not found"}
        if "failover-refused" in stream["url"]:
            return 500, {"detail": "No failover source"}
        return 200, {"message": "Failover triggered", "stream_id": parts[1]}
    if len(parts) == 2 and parts[0] == "streams":
        stream = _streams.get(parts[1])
        if stream is None:
            return 404, {"detail": "Stream not found"}
        if method == "DELETE":
            del _streams[parts[1]]
            return 200, {"message": "Stream deleted"}
        return 200, {
            "stream": _listed(parts[1], stream),
            "clients": [],
            "client_count": 1,
        }
    return 404, {"detail": "Not Found"}
