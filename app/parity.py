"""
Parity provider: a large, deterministic Xtream catalogue for backend testing.

m3u-editor's Rust worker is checked against its PHP jobs by importing the same provider data
into two database copies and comparing every row. This module is that provider: username
``parity``, with the password naming the scenario:

- ``base``: the catalogue.
- ``changed``: the same catalogue a sync later: renamed, removed and added categories, removed,
  moved, renamed and added streams, series with a newer ``last_modified`` and different
  episode lists.
- ``faulty``: the base listings, with some ``get_vod_info`` / ``get_series_info`` calls
  failing (HTTP 500) and one ``get_vod_info`` rate limited (HTTP 429).
- ``limited``: the base catalogue, with ``get_series_info`` for one series rate limited
  (HTTP 429), so a batch of series calls must stop there.
- ``empty``: the base categories with no live or VOD streams, as a provider blip answers, so
  an import must keep the streams it already has.
- ``reshuffled``: the base catalogue rearranged: categories listed in reverse order, streams
  and series moved to other categories or listed under a second one too, a live category and
  a series category left empty, and two movies sharing their ids with live streams.

Everything is derived from item indexes (no randomness, no clock), so every request returns
the same bytes. The data carries the edge cases imports must survive: duplicate names,
unicode, empty and missing ids, numeric strings, ``"0"`` titles, missing container
extensions, ids typed as strings or integers. It never affects the public test accounts.
"""

from __future__ import annotations

import zlib
from functools import lru_cache

USERNAME = "parity"
SCENARIOS = ("base", "changed", "faulty", "limited", "empty", "reshuffled")

# The series whose get_series_info the "limited" scenario answers with HTTP 429
RATE_LIMITED_SERIES = 300024

LIVE_CATEGORY_COUNT = 40
LIVE_STREAM_COUNT = 3000
VOD_CATEGORY_COUNT = 24
VOD_STREAM_COUNT = 2400
SERIES_CATEGORY_COUNT = 12
SERIES_COUNT = 480

# Fixed epoch for every timestamp in the catalogue (2024-01-01 00:00:00 UTC)
EPOCH = 1704067200

_LIVE_TOPICS = [
    "News",
    "Sports",
    "Entertainment",
    "Movies",
    "Kids",
    "Music",
    "Documentary",
    "Regional",
]
_REGIONS = ["US", "UK", "CA", "AU", "FR", "DE", "ES", "JP"]
_GENRES = [
    "Action",
    "Comedy",
    "Drama",
    "Horror",
    "Sci-Fi",
    "Romance",
    "Thriller",
    "Animation",
]


def is_parity(username: str | None, password: str | None) -> bool:
    return username == USERNAME and password in SCENARIOS


def _h(value: str) -> int:
    return zlib.crc32(value.encode())


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------


def _live_categories(scenario: str) -> list[dict]:
    categories = []
    for i in range(1, LIVE_CATEGORY_COUNT + 1):
        region = _REGIONS[i % len(_REGIONS)]
        topic = _LIVE_TOPICS[i % len(_LIVE_TOPICS)]
        name = f"{region} | {topic} {i:02d}"
        if i % 9 == 0:
            name = f"{region} | Français & Ñoño {i:02d}"
        if i % 13 == 0:
            name = f"{region} | 日本 / Asia {i:02d}"
        if scenario == "changed" and i % 7 == 0:
            name = f"{name} (renamed)"
        if scenario == "changed" and i == LIVE_CATEGORY_COUNT:
            continue  # removed by the provider
        categories.append(
            {"category_id": str(i), "category_name": name, "parent_id": 0}
        )
    if scenario == "changed":
        for i in (LIVE_CATEGORY_COUNT + 1, LIVE_CATEGORY_COUNT + 2):
            categories.append(
                {
                    "category_id": str(i),
                    "category_name": f"New | Category {i}",
                    "parent_id": 0,
                }
            )
    return categories


def _vod_categories(scenario: str) -> list[dict]:
    categories = []
    for i in range(1, VOD_CATEGORY_COUNT + 1):
        name = f"{_GENRES[i % len(_GENRES)]} {i:02d}"
        if i % 8 == 0:
            name = f"Clásicos {i:02d}"
        if scenario == "changed" and i % 6 == 0:
            name = f"{name} (renamed)"
        categories.append(
            {"category_id": str(1000 + i), "category_name": name, "parent_id": 0}
        )
    if scenario == "changed":
        categories.append(
            {"category_id": "1999", "category_name": "New Releases", "parent_id": 0}
        )
    return categories


def _series_categories(scenario: str) -> list[dict]:
    categories = []
    for i in range(1, SERIES_CATEGORY_COUNT + 1):
        name = f"Series {_GENRES[i % len(_GENRES)]} {i:02d}"
        if scenario == "changed" and i % 5 == 0:
            name = f"{name} (renamed)"
        categories.append(
            {"category_id": str(2000 + i), "category_name": name, "parent_id": 0}
        )
    return categories


# ---------------------------------------------------------------------------
# Live streams
# ---------------------------------------------------------------------------


def _live_category_for(index: int, scenario: str) -> int:
    category = index % LIVE_CATEGORY_COUNT + 1
    if scenario == "changed" and index % 17 == 0:
        category = (
            category % (LIVE_CATEGORY_COUNT - 1) + 1
        )  # moved to the next category
    return category


def _live_streams(scenario: str) -> list[dict]:
    streams = []
    total = LIVE_STREAM_COUNT + (60 if scenario == "changed" else 0)
    for i in range(1, total + 1):
        if scenario == "changed" and i <= LIVE_STREAM_COUNT and i % 13 == 0:
            continue  # removed by the provider
        category = _live_category_for(i, scenario)
        if scenario == "changed" and category == LIVE_CATEGORY_COUNT:
            category = 1  # its category was removed
        if i > LIVE_STREAM_COUNT:
            category = LIVE_CATEGORY_COUNT + 1 + i % 2
        region = _REGIONS[category % len(_REGIONS)]
        name = f"{region} | Channel {i}"
        if i % 50 == 0:
            # A duplicate name in the same group (`i - 40` shares this category)
            name = f"{region} | Channel {i - LIVE_CATEGORY_COUNT}"
        if i % 31 == 0:
            name = f"{region} | Chaîne Spéciale {i} ✓"
        if i % 97 == 0:
            name = f"{region} | Channel {i} HD"
        if scenario == "changed" and i % 19 == 0:
            name = f"{name} (new name)"
        epg_id = f"channel{i}.{region.lower()}"
        if i % 11 == 0:
            epg_id = ""
        elif i % 23 == 0:
            epg_id = f"channel{i - 1}.{region.lower()}"  # shared EPG id
        streams.append(
            {
                "num": i,
                "name": name,
                "stream_type": "live",
                "stream_id": i,
                "stream_icon": ""
                if i % 10 == 0
                else f"https://img.parity.test/live/{i}.png",
                "epg_channel_id": None if i % 29 == 0 else epg_id,
                "added": str(EPOCH + i * 60),
                "is_adult": 0,
                "category_id": str(category),
                "category_ids": [category],
                "custom_sid": "" if i % 3 else None,
                "tv_archive": 1 if i % 7 == 0 else 0,
                "direct_source": "",
                "tv_archive_duration": 3 if i % 7 == 0 else 0,
                "thumbnail": "",
            }
        )
    return streams


# ---------------------------------------------------------------------------
# VOD
# ---------------------------------------------------------------------------


def _vod_streams(scenario: str) -> list[dict]:
    streams = []
    total = VOD_STREAM_COUNT + (40 if scenario == "changed" else 0)
    for i in range(1, total + 1):
        if scenario == "changed" and i <= VOD_STREAM_COUNT and i % 11 == 0:
            continue  # removed by the provider
        stream_id = 100000 + i
        category = 1000 + i % VOD_CATEGORY_COUNT + 1
        if i > VOD_STREAM_COUNT:
            category = 1999
        year = 1960 + i % 64
        name = f"Movie {i} ({year})"
        if i % 25 == 0:
            name = f"Película {i} · Edición Especial ({year})"
        if i % 40 == 0:
            name = f"Movie {i - 1} ({year})"
        if scenario == "changed" and i % 21 == 0:
            name = f"{name} [Remastered]"
        tmdb: object = 500000 + i
        if i % 9 == 0:
            tmdb = str(500000 + i)
        if i % 14 == 0:
            tmdb = ""
        if i % 33 == 0:
            tmdb = "0"
        entry = {
            "num": i,
            "name": name,
            "stream_type": "movie",
            "stream_id": stream_id,
            "stream_icon": f"https://img.parity.test/vod/{stream_id}.jpg",
            "rating": "" if i % 12 == 0 else f"{(i % 90) / 10 + 1:.1f}",
            "rating_5based": round(((i % 90) / 10 + 1) / 2, 2),
            "tmdb": tmdb,
            "added": str(EPOCH + i * 3600),
            "is_adult": 0,
            "category_id": str(category),
            "category_ids": [category],
            "container_extension": ["mkv", "mp4", "avi"][i % 3],
            "custom_sid": None,
            "direct_source": "",
        }
        if i % 4:
            entry["year"] = str(year)
        streams.append(entry)
    return streams


def vod_info(scenario: str, vod_id: str) -> tuple[int, object]:
    """``get_vod_info``: (status, body)."""
    if (
        not vod_id.isdigit()
        or not 100001 <= int(vod_id) <= 100000 + VOD_STREAM_COUNT + 40
    ):
        return 404, {"error": "VOD not found"}
    h = _h(vod_id)
    if scenario == "faulty":
        if int(vod_id) == 100037:
            return 429, {"error": "rate limited"}
        if h % 97 == 0:
            return 500, "oops"
    index = int(vod_id) - 100000
    if h % 53 == 0:
        return 200, []  # an empty response, as some providers send for unknown titles
    year = 1960 + index % 64
    info = {
        "tmdb_id": None
        if h % 5 == 0
        else (str(500000 + index) if h % 2 else 500000 + index),
        "name": f"Movie {index} ({year})",
        "o_name": f"Movie {index}",
        "cover_big": f"https://img.parity.test/vod/{vod_id}/cover.jpg",
        "movie_image": f"https://img.parity.test/vod/{vod_id}/poster.jpg",
        "release_date": "" if h % 6 == 0 else f"{year}-0{1 + h % 9}-1{h % 10}",
        "releasedate": f"{year}-01-01" if h % 6 == 0 else None,
        "youtube_trailer": "" if h % 4 else f"yt{h % 100000}",
        "director": "Jane Doe" if h % 2 else "",
        "actors": "A. Actor, B. Actor",
        "cast": "A. Actor, B. Actor",
        "description": f'Plot for movie {index} with slashes / and quotes "q" · é',
        "plot": f"Plot for movie {index}",
        "genre": _GENRES[index % len(_GENRES)],
        "backdrop_path": [f"https://img.parity.test/vod/{vod_id}/backdrop.jpg"]
        if h % 3
        else [],
        "duration_secs": 5400 + h % 3600,
        "duration": "01:30:00",
        "bitrate": h % 9000,
        "rating": f"{(h % 90) / 10:.1f}",
        "country": "US",
    }
    if scenario == "changed" and index % 7 == 0:
        info["plot"] = f"Updated plot for movie {index}"
    movie_data = {
        "stream_id": int(vod_id),
        "name": info["name"],
        "added": str(EPOCH + index * 3600),
        "category_id": str(1000 + index % VOD_CATEGORY_COUNT + 1),
        "container_extension": ["mkv", "mp4", "avi"][index % 3],
        "custom_sid": None,
        "direct_source": "",
    }
    return 200, {"info": info, "movie_data": movie_data}


# ---------------------------------------------------------------------------
# Series
# ---------------------------------------------------------------------------


def _series(scenario: str) -> list[dict]:
    series = []
    for i in range(1, SERIES_COUNT + 1):
        if scenario == "changed" and i % 23 == 0:
            continue  # removed by the provider
        series_id = 300000 + i
        category = 2000 + i % SERIES_CATEGORY_COUNT + 1
        if scenario == "changed" and i % 29 == 0:
            category = (
                2000 + (i + 1) % SERIES_CATEGORY_COUNT + 1
            )  # moved to another category
        name = f"Show {i}"
        if i % 30 == 0:
            name = f"Show {i - 1}"
        if i % 17 == 0:
            name = f"Série Spéciale {i} ✓"
        last_modified = EPOCH + i * 86400
        if scenario == "changed" and i % 5 == 0:
            last_modified += 7 * 86400
        series.append(
            {
                "num": i,
                "name": name,
                "title": name,
                "series_id": series_id,
                "cover": ""
                if i % 19 == 0
                else f"https://img.parity.test/series/{series_id}.jpg",
                "plot": f"Plot of show {i}",
                "cast": "C. Actor",
                "director": "",
                "genre": _GENRES[i % len(_GENRES)],
                "releaseDate": f"{2000 + i % 24}-05-01",
                "release_date": f"{2000 + i % 24}-05-01",
                "last_modified": str(last_modified),
                "rating": f"{(i % 90) / 10:.1f}",
                "rating_5based": round((i % 90) / 20, 2),
                "backdrop_path": [
                    f"https://img.parity.test/series/{series_id}/backdrop.jpg"
                ]
                if i % 2
                else [],
                "youtube_trailer": "",
                "tmdb": "" if i % 6 == 0 else str(700000 + i),
                "episode_run_time": "45",
                "category_id": str(category),
                "category_ids": [category],
            }
        )
    return series


def series_info(scenario: str, series_id: int) -> tuple[int, object]:
    """``get_series_info``: (status, body)."""
    index = series_id - 300000
    if not 1 <= index <= SERIES_COUNT:
        return 404, {"error": "Series not found or not enabled"}
    sid = str(series_id)
    h = _h(sid)
    if scenario == "faulty" and h % 11 == 0:
        return 500, "oops"
    if scenario == "limited" and series_id == RATE_LIMITED_SERIES:
        return 429, {"error": "rate limited"}
    changed = scenario == "changed"
    info = {
        "name": f"Show {index}",
        "cover": f"https://img.parity.test/series/{sid}.jpg",
        "plot": f"Plot of show {index}",
        "cast": "C. Actor",
        "director": "",
        "genre": _GENRES[index % len(_GENRES)],
        "releaseDate": f"{2000 + index % 24}-05-01",
        "last_modified": str(
            EPOCH + index * 86400 + (7 * 86400 if changed and index % 5 == 0 else 0)
        ),
        "rating": f"{(index % 90) / 10:.1f}",
        "backdrop_path": [f"https://img.parity.test/series/{sid}/backdrop.jpg"],
        "youtube_trailer": "",
        "tmdb": "" if index % 6 == 0 else str(700000 + index),
        "category_id": str(2000 + index % SERIES_CATEGORY_COUNT + 1),
    }
    if h % 37 == 0:
        return 200, {"info": info, "episodes": [], "seasons": []}

    seasons = []
    episodes: dict[str, list[dict]] = {}
    for season in range(1, 2 + h % 3):
        seasons.append(
            {
                "season_number": season,
                "name": f"Season {season} · Ü",
                "id": h % 9000 + season,
                "episode_count": 3,
                "cover": f"/c{season}.jpg",
                "cover_big": f"/c{season}_big.jpg",
                "tmdb": h % 777 if season == 2 else None,
                "plot": f"Season plot {season}",
            }
        )
        count = (2 if season == 1 else 4) if changed and index % 5 == 0 else 3
        season_episodes = []
        for number in range(1, count + 1):
            episode_id = (h % 100000) * 10 + season * 5 + number
            title = f"S{season:02d}E{number:02d} - Episode {number}"
            if number == 3:
                title = f"Plain title 日本 {number}"
            if number == 2 and season == 1 and h % 2:
                title = "0"
            season_episodes.append(
                {
                    "id": str(episode_id),
                    "episode_num": number,
                    "title": title,
                    "container_extension": "mkv" if number % 2 else None,
                    "custom_sid": None if number % 2 else "x",
                    "added": str(EPOCH + episode_id),
                    "season": season,
                    "direct_source": "",
                    "info": {
                        "plot": None if number == 1 else f"Ep plot {number}",
                        "duration_secs": 1500 + number,
                        "duration": "00:25:00",
                        "tmdb_id": 900 + number if number == 2 else None,
                        "release_date": f"2020-01-0{number}",
                        "movie_image": f"/e{episode_id}.jpg",
                        "bitrate": 0,
                        "rating": 7,
                    },
                }
            )
        episodes[str(season)] = season_episodes
    return 200, {"info": info, "episodes": episodes, "seasons": seasons}


# ---------------------------------------------------------------------------
# Stream checks
# ---------------------------------------------------------------------------

# Bytes a live stream answers with: MPEG-TS null packets (sync byte, PID 0x1FFF)
TS_PACKETS = (b"\x47\x1f\xff\x10" + b"\xff" * 184) * 8

# How long a slow stream takes to answer, longer than the scrubber's 1-second test timeout
SLOW_SECONDS = 2.5


def stream_check(stream_id: str, hop: int) -> tuple[int, str | None, float]:
    """How a parity stream URL answers a channel check: (status, redirect target, delay).

    Live streams (``/live/parity/<scenario>/<id>.<ext>``) answer by their index, so checkers
    see every outcome: playing, dead (404, 500), redirected once, stuck in a redirect loop
    (more hops than an HTTP client follows) and too slow for a short timeout. Ids that
    aren't numbers are dead.
    """
    try:
        i = int(stream_id.split(".")[0])
    except ValueError:
        return 404, None, 0.0
    if i % 6 == 0:
        return 404, None, 0.0
    if i % 8 == 0:
        return 500, None, 0.0
    if i % 59 == 0:
        return 302, f"?hop={hop + 1}", 0.0  # never ends
    if i % 15 == 1 and hop == 0:
        return 302, "?hop=1", 0.0
    if i % 53 == 0:
        return 200, None, SLOW_SECONDS
    return 200, None, 0.0


# ---------------------------------------------------------------------------
# Listings and M3U
# ---------------------------------------------------------------------------


def _relisted(
    items: list[dict], moved: int, emptied: int, again: int, after
) -> list[dict]:
    """Items moved to the category ``after`` gives every ``moved``-th one (and out of the
    ``emptied`` category), with every ``again``-th one listed under the following category too."""
    key = "series_id" if "series_id" in items[0] else "stream_id"
    relisted = []
    for item in items:
        index = item[key] % 100000
        category = int(item["category_id"])
        if index % moved == 0 or category == emptied:
            category = after(category)
        if category == emptied:
            category = after(category)
        entry = {**item, "category_id": str(category), "category_ids": [category]}
        relisted.append(entry)
        if index % again == 0:
            other = after(category)
            if other == emptied:
                other = after(other)
            relisted.append(
                {**entry, "category_id": str(other), "category_ids": [other]}
            )
    return relisted


def _reshuffled(data: dict[str, list[dict]]) -> dict[str, list[dict]]:
    def cycle(first: int, count: int):
        return lambda category: first + (category - first + 1) % count

    vod = _relisted(data["vod_streams"], 29, -1, 43, cycle(1001, VOD_CATEGORY_COUNT))
    # Two movies whose ids are live stream ids
    for stream_id in (5, 6):
        vod.append(
            {**vod[0], "stream_id": stream_id, "name": f"Movie Twin {stream_id}"}
        )
    return {
        "live_categories": list(reversed(data["live_categories"])),
        "vod_categories": list(reversed(data["vod_categories"])),
        "series_categories": list(reversed(data["series_categories"])),
        "live_streams": _relisted(
            data["live_streams"], 41, 9, 37, cycle(1, LIVE_CATEGORY_COUNT)
        ),
        "vod_streams": vod,
        "series": _relisted(
            data["series"], 31, 2004, 17, cycle(2001, SERIES_CATEGORY_COUNT)
        ),
    }


@lru_cache(maxsize=None)
def listings(scenario: str) -> dict[str, list[dict]]:
    listing_scenario = (
        "base" if scenario in ("faulty", "empty", "reshuffled") else scenario
    )
    empty = scenario == "empty"
    data = {
        "live_categories": _live_categories(listing_scenario),
        "vod_categories": _vod_categories(listing_scenario),
        "series_categories": _series_categories(listing_scenario),
        "live_streams": [] if empty else _live_streams(listing_scenario),
        "vod_streams": [] if empty else _vod_streams(listing_scenario),
        "series": _series(listing_scenario),
    }
    return _reshuffled(data) if scenario == "reshuffled" else data


def filtered(items: list[dict], category_id: str | None) -> list[dict]:
    if not category_id or category_id == "all":
        return items
    return [item for item in items if item["category_id"] == category_id]


@lru_cache(maxsize=None)
def m3u(scenario: str, base_url: str) -> str:
    """The live channels as an ``m3u_plus`` playlist, with the attributes imports parse."""
    data = listings(scenario)
    names = {
        category["category_id"]: category["category_name"]
        for category in data["live_categories"]
    }
    lines = ["#EXTM3U"]
    for stream in data["live_streams"]:
        i = stream["stream_id"]
        attributes = [
            f'tvg-id="{stream["epg_channel_id"] or ""}"',
            f'tvg-name="{stream["name"]}"',
            f'tvg-logo="{stream["stream_icon"]}"',
            f'group-title="{names.get(stream["category_id"], "")}"',
        ]
        if i % 5 == 0:
            attributes.append(f'tvg-chno="{i}"')
        if stream["tv_archive"]:
            attributes.append('catchup="default" catchup-days="3"')
        if i % 43 == 0:
            attributes.append('tvg-shift="-2"')
        lines.append(f"#EXTINF:-1 {' '.join(attributes)},{stream['name']}")
        if i % 37 == 0:
            lines.append("#EXTVLCOPT:http-user-agent=ParityAgent/1.0")
        if i % 41 == 0:
            lines.append("#KODIPROP:inputstream.adaptive.manifest_type=hls")
        lines.append(f"{base_url}/live/{USERNAME}/{scenario}/{i}.ts")
    return "\n".join(lines) + "\n"
