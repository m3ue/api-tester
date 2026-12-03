"""
Viewers and watch progress (m3u-editor's viewer/progress API).

Progress lives in memory per process: anything a tester watches shows up in
Continue Watching until the server restarts. Each viewer starts with a few
seeded entries so the Home screen's Continue Watching rail is populated on a
fresh install (for store screenshots and reviewers), and the seeds come back
on restart.
"""

from __future__ import annotations

import time

from app.data import (
    EPISODES_BY_ID,
    FILMS,
    SERIES_BY_ID,
    VOD_BY_ID,
    VOD_INFO,
    VOD_KEY_BY_ID,
    art,
)

VIEWERS: list[dict] = [
    {"id": 1, "ulid": "01JDEMOVIEWER0000000000ADMN", "name": "Demo", "is_admin": True},
    {"id": 2, "ulid": "01JDEMOVIEWER0000000000KIDS", "name": "Kids", "is_admin": False},
]
_VIEWER_IDS = {viewer["ulid"] for viewer in VIEWERS}

# Bounds memory: this server is public, so cap what any viewer can store.
_MAX_ENTRIES_PER_VIEWER = 200

# (content_type, stream_id, fraction watched, minutes ago)
_SEEDS: dict[str, list[tuple[str, str, float, int]]] = {
    "01JDEMOVIEWER0000000000ADMN": [
        ("vod", "1101", 0.38, 25),  # Night of the Living Dead
        ("episode", "6002", 0.55, 90),  # Caminandes S1E2
        ("vod", "1004", 0.62, 60 * 20),  # Sintel
        ("vod", "1102", 0.21, 60 * 30),  # His Girl Friday
        ("episode", "3005", 0.44, 60 * 48),  # Blender Open Movies S2E2
    ],
    "01JDEMOVIEWER0000000000KIDS": [
        ("episode", "6001", 0.5, 40),  # Caminandes S1E1
        ("vod", "1001", 0.3, 60 * 6),  # Big Buck Bunny
    ],
}

# viewer ulid -> {(content_type, stream_id): record}
_STORE: dict[str, dict[tuple[str, str], dict]] = {}


def _duration(content_type: str, stream_id: str) -> int:
    if content_type == "episode" and stream_id in EPISODES_BY_ID:
        return EPISODES_BY_ID[stream_id]["info"]["duration_secs"]
    if stream_id in VOD_INFO:
        return VOD_INFO[stream_id]["duration_secs"]
    return 0


def _seed() -> None:
    now = int(time.time())
    for ulid, seeds in _SEEDS.items():
        records = _STORE.setdefault(ulid, {})
        for content_type, stream_id, fraction, minutes_ago in seeds:
            duration = _duration(content_type, stream_id)
            records[(content_type, stream_id)] = {
                "content_type": content_type,
                "stream_id": stream_id,
                "position_seconds": int(duration * fraction),
                "duration_seconds": duration,
                "completed": False,
                "updated_at": now - minutes_ago * 60,
            }


_seed()


def known_viewer(ulid: str | None) -> bool:
    return ulid in _VIEWER_IDS


def _enrich(record: dict, ulid: str) -> dict:
    """Shape a record like m3u-editor does, with title and artwork for the rail."""
    content_type = record["content_type"]
    stream_id = record["stream_id"]
    payload = {
        "viewer_id": ulid,
        "content_type": content_type,
        "stream_id": int(stream_id),
        "position_seconds": record["position_seconds"],
        "duration_seconds": record["duration_seconds"],
        "completed": record["completed"],
        "updated_at": record["updated_at"],
    }
    if content_type == "episode" and stream_id in EPISODES_BY_ID:
        episode = EPISODES_BY_ID[stream_id]
        series = SERIES_BY_ID.get(episode["series_id"], {})
        payload.update(
            {
                "series_id": episode["series_id"],
                "season_number": episode["season"],
                "episode_number": episode["episode_num"],
                "title": series.get("name"),
                "series_name": series.get("name"),
                "episode_title": episode["title"],
                "thumbnail_url": series.get("cover"),
                "backdrop_url": episode["info"]["movie_image"],
                "plot": episode["info"]["plot"],
                "rating": series.get("rating"),
                "genre": series.get("genre"),
                "year": series.get("releaseDate", "")[:4] or None,
            }
        )
    elif stream_id in VOD_BY_ID:
        vod = VOD_BY_ID[stream_id]
        film = FILMS[VOD_KEY_BY_ID[stream_id]]
        payload.update(
            {
                "title": vod["name"],
                "thumbnail_url": vod["stream_icon"],
                "backdrop_url": art(VOD_KEY_BY_ID[stream_id], "backdrop.jpg"),
                "plot": film["plot"],
                "rating": vod["rating"],
                "genre": film["genre"],
                "year": vod["year"],
                "tmdb_id": vod["tmdb_id"] or None,
            }
        )
    return payload


def get_progress(ulid: str, content_type: str, stream_id: str) -> dict | None:
    record = _STORE.get(ulid, {}).get((content_type, str(stream_id)))
    return _enrich(record, ulid) if record else None


def get_series_progress(ulid: str, series_id: int) -> list[dict]:
    return [
        _enrich(record, ulid)
        for (content_type, stream_id), record in _STORE.get(ulid, {}).items()
        if content_type == "episode"
        and EPISODES_BY_ID.get(stream_id, {}).get("series_id") == series_id
    ]


def get_recently_watched(ulid: str, content_type: str | None, limit: int) -> list[dict]:
    records = [
        record
        for record in _STORE.get(ulid, {}).values()
        if not record["completed"]
        and record["position_seconds"] > 0
        and (content_type is None or record["content_type"] == content_type)
    ]
    records.sort(key=lambda record: record["updated_at"], reverse=True)
    return [_enrich(record, ulid) for record in records[: max(0, limit)]]


def update_progress(ulid: str, fields: dict) -> bool:
    content_type = str(fields.get("content_type") or "vod")
    stream_id = str(fields.get("stream_id") or "").strip()
    if content_type not in ("vod", "episode", "live") or not stream_id.isdigit():
        return False
    records = _STORE.setdefault(ulid, {})
    if (content_type, stream_id) not in records and len(
        records
    ) >= _MAX_ENTRIES_PER_VIEWER:
        oldest = min(records, key=lambda key: records[key]["updated_at"])
        del records[oldest]

    def as_int(value) -> int:
        try:
            return max(0, int(float(value)))
        except (TypeError, ValueError):
            return 0

    duration = as_int(fields.get("duration_seconds")) or _duration(
        content_type, stream_id
    )
    records[(content_type, stream_id)] = {
        "content_type": content_type,
        "stream_id": stream_id,
        "position_seconds": as_int(fields.get("position_seconds")),
        "duration_seconds": duration,
        "completed": str(fields.get("completed")).lower() in ("1", "true"),
        "updated_at": int(time.time()),
    }
    return True
