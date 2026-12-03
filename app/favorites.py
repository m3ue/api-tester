"""
Viewer favorites (m3u-editor's get_favorites / toggle_favorite / sync_favorites).

Like watch progress, favorites live in memory per process and reset on
restart. Each viewer starts with a few seeded favorites so the app's Favorites
rows are populated on a fresh install.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.data import LIVE_STREAMS_BY_ID, SERIES_BY_ID, VOD_BY_ID

CONTENT_TYPES = ("live", "vod", "series", "aiostreams")

# Bounds memory: this server is public, so cap what any viewer can store.
_MAX_FAVORITES_PER_VIEWER = 200

# Fields that only apply to aiostreams favorites, echoed back as sent.
_AIO_FIELDS = ("aio_integration_id", "title", "thumbnail_url", "item_type")

# (content_type, stream_id, days ago)
_SEEDS: dict[str, list[tuple[str, int, int]]] = {
    "01JDEMOVIEWER0000000000ADMN": [
        ("live", 304, 1),  # Classic Cinema
        ("live", 101, 3),  # Demo News 24
        ("vod", 1007, 2),  # Sprite Fright
        ("vod", 1103, 5),  # The General
        ("series", 2004, 4),  # Caminandes
    ],
    "01JDEMOVIEWER0000000000KIDS": [
        ("live", 401, 1),  # Kids Zone
        ("vod", 1001, 2),  # Big Buck Bunny
        ("series", 2004, 3),  # Caminandes
    ],
}

# viewer ulid -> {(content_type, stream id or aio item id): favorite}
_STORE: dict[str, dict[tuple[str, str], dict]] = {}


def _timestamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%S.000000Z")


def _tmdb_id(content_type: str, stream_id: int) -> str | None:
    """Server-resolved cross-reference id, like m3u-editor (never from the client)."""
    if content_type == "vod":
        tmdb_id = VOD_BY_ID.get(str(stream_id), {}).get("tmdb_id")
    elif content_type == "series":
        tmdb_id = SERIES_BY_ID.get(stream_id, {}).get("tmdb_id")
    else:
        tmdb_id = None
    return str(tmdb_id) if tmdb_id else None


def _exists(content_type: str, stream_id: int) -> bool:
    if content_type == "live":
        return str(stream_id) in LIVE_STREAMS_BY_ID
    if content_type == "vod":
        return str(stream_id) in VOD_BY_ID
    return stream_id in SERIES_BY_ID


def _favorite(
    content_type: str,
    stream_id: int | None,
    aio_item_id: str | None,
    favorited_at: datetime,
    extra: dict | None = None,
) -> dict:
    is_aio = content_type == "aiostreams"
    extra = extra or {}
    favorite = {
        "content_type": content_type,
        "stream_id": None if is_aio else stream_id,
        "aio_item_id": aio_item_id if is_aio else None,
        "imdb_id": extra.get("imdb_id") if is_aio else None,
        "tmdb_id": extra.get("tmdb_id")
        if is_aio
        else _tmdb_id(content_type, stream_id),
        "favorited_at": _timestamp(favorited_at),
    }
    for field in _AIO_FIELDS:
        favorite[field] = extra.get(field) if is_aio else None
    if favorite["aio_integration_id"] is not None:
        try:
            favorite["aio_integration_id"] = int(favorite["aio_integration_id"])
        except (TypeError, ValueError):
            favorite["aio_integration_id"] = None
    return favorite


def _seed() -> None:
    now = datetime.now(timezone.utc)
    for ulid, seeds in _SEEDS.items():
        records = _STORE.setdefault(ulid, {})
        for content_type, stream_id, days_ago in seeds:
            records[(content_type, str(stream_id))] = _favorite(
                content_type, stream_id, None, now - timedelta(days=days_ago)
            )


_seed()


def _key(fields: dict) -> tuple[str, str] | None:
    """(content_type, id) for a request item, or None when it is invalid."""
    content_type = fields.get("content_type")
    if content_type not in CONTENT_TYPES:
        return None
    if content_type == "aiostreams":
        aio_item_id = str(fields.get("aio_item_id") or "").strip()
        return (content_type, aio_item_id) if aio_item_id else None
    stream_id = str(fields.get("stream_id") or "").strip()
    if not stream_id.isdigit() or int(stream_id) == 0:
        return None
    return content_type, str(int(stream_id))


def _store(ulid: str, key: tuple[str, str], fields: dict) -> None:
    content_type, item_id = key
    is_aio = content_type == "aiostreams"
    if not is_aio and not _exists(content_type, int(item_id)):
        # m3u-editor stores ids it can't resolve too; this server only
        # remembers its own catalog so a public instance can't be filled up.
        return
    records = _STORE.setdefault(ulid, {})
    if key not in records and len(records) >= _MAX_FAVORITES_PER_VIEWER:
        oldest = min(records, key=lambda k: records[k]["favorited_at"])
        del records[oldest]
    records[key] = _favorite(
        content_type,
        None if is_aio else int(item_id),
        item_id if is_aio else None,
        datetime.now(timezone.utc),
        fields,
    )


def get_favorites(
    ulid: str, content_type: str | None = None, imdb_id: str | None = None
) -> list[dict]:
    favorites = list(_STORE.get(ulid, {}).values())
    if content_type in CONTENT_TYPES:
        favorites = [f for f in favorites if f["content_type"] == content_type]
    if imdb_id:
        favorites = [f for f in favorites if f["imdb_id"] == imdb_id]
    return sorted(favorites, key=lambda f: f["favorited_at"], reverse=True)


def toggle_favorite(ulid: str, fields: dict) -> tuple[bool, str | None]:
    """(favorited, error). Idempotent, like m3u-editor."""
    if fields.get("content_type") not in CONTENT_TYPES:
        return False, "content_type must be one of live, vod, series, aiostreams"
    key = _key(fields)
    if key is None:
        return False, "stream_id or aio_item_id is required"
    favorited = str(fields.get("favorited", "true")).lower() not in (
        "0",
        "false",
        "no",
        "off",
        "",
    )
    if favorited:
        _store(ulid, key, fields)
    else:
        _STORE.get(ulid, {}).pop(key, None)
    return favorited, None


def sync_favorites(ulid: str, items: list) -> list[dict]:
    """Union the client's local favorites into the viewer's; never removes any."""
    for item in items:
        if isinstance(item, dict) and (key := _key(item)) is not None:
            if key not in _STORE.get(ulid, {}):
                _store(ulid, key, item)
    return get_favorites(ulid)
