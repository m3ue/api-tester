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
    if method == "GET" and parts == ["streams"]:
        listed = [_listed(stream_id, stream) for stream_id, stream in _streams.items()]
        return 200, {"streams": listed, "total": len(listed)}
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
