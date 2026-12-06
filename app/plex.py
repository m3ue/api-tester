"""
Parity Plex server: a deterministic Plex API for backend testing.

m3u-editor's Plex library sync (``SyncMediaServer`` with ``PlexService``) is checked against
its Rust worker port by syncing the same library into two database copies and comparing every
row. This module answers the Plex endpoints the sync reads (JSON, at the server root). The
``X-Plex-Token`` names the scenario, ``parity-{scenario}``:

- ``base``: two movie sections, a TV section and a music one (which the sync skips).
- ``changed``: the same server a sync later: removed, renamed, re-genred and added movies,
  a removed show and changed episode lists.
- ``flaky``: the base server, with one show's seasons and one season's episodes failing
  (HTTP 500), and one show's details too, so the sync keeps that content's stale rows.
- ``down``: the base server with the first movie section's listing failing (HTTP 500), which
  fails the whole sync.

Everything is derived from item indexes (no randomness, no clock). The items carry the shapes
the sync must handle: missing genres, years, durations and summaries, an audience rating with
and without a critic rating, cast with absolute, relative and missing thumbs, directors
without a tag, tmdb/tvdb/imdb guids in any order, upper-case and missing containers, items
without media, seasons without an index.
"""

from __future__ import annotations

import zlib

TOKEN_PREFIX = "parity-"
SCENARIOS = ("base", "changed", "flaky", "down")

SECTIONS = [
    {"key": "1", "type": "movie", "title": "Movies"},
    {"key": "2", "type": "show", "title": "TV Shows"},
    {"key": "3", "type": "movie", "title": "Kids Movies"},
    {"key": "4", "type": "artist", "title": "Music"},
]

MOVIES_PER_SECTION = {"1": 120, "3": 30}
SHOW_COUNT = 14

_GENRES = [
    "Action",
    "Comedy",
    "Drama",
    "Sci-Fi",
    "Documentary",
    "Animation",
    "Thriller",
]
_CONTAINERS = ["mkv", "MP4", "avi", None]
_RATINGS = ["PG-13", "R", "TV-MA", None, "G"]


def _h(value: str) -> int:
    return zlib.crc32(value.encode())


def scenario(headers: dict[str, str], query: dict[str, str]) -> str | None:
    """The scenario the request's token names, or None for an unknown token."""
    token = headers.get("x-plex-token") or query.get("X-Plex-Token") or ""
    name = token.removeprefix(TOKEN_PREFIX)
    return name if token.startswith(TOKEN_PREFIX) and name in SCENARIOS else None


def _roles(seed: int) -> list[dict]:
    roles = []
    for index in range(seed % 4):
        role = {"tag": f"Actor {(seed + index) % 53}", "role": f"Role {index}"}
        if (seed + index) % 3 == 0:
            role["thumb"] = (
                f"https://metadata-static.plex.tv/people/{(seed + index) % 53}.jpg"
            )
        elif (seed + index) % 3 == 1:
            role["thumb"] = f"/library/people/{(seed + index) % 53}/thumb"
        if (seed + index) % 5 == 0:
            del role["role"]
        roles.append(role)
    return roles


def _guids(seed: int) -> list[dict]:
    guids = []
    if seed % 5:
        guids.append({"id": f"tmdb://{800 + seed}"})
    if seed % 3:
        guids.append({"id": f"imdb://tt{seed:07d}"})
    if seed % 4 == 0:
        guids.append({"id": f"tvdb://{9000 + seed}"})
    if seed % 6 == 0:
        guids.reverse()
    return guids


def _common(seed: int) -> dict:
    item: dict = {}
    if seed % 7:
        item["year"] = 1980 + seed % 44
    if seed % 9:
        item["originallyAvailableAt"] = (
            f"{1980 + seed % 44}-{1 + seed % 12:02d}-{1 + seed % 28:02d}"
        )
    if seed % 6:
        item["summary"] = f"Summary {seed}"
    if seed % 4:
        item["audienceRating"] = round((seed % 90) / 10, 1)
    if seed % 3:
        item["rating"] = round((seed % 70) / 10, 1)
    if seed % 5 != 3:
        item["contentRating"] = _RATINGS[seed % len(_RATINGS)]
    if seed % 8:
        item["Genre"] = [
            {"tag": _GENRES[(seed + offset) % len(_GENRES)]}
            for offset in range(1 + seed % 3)
        ]
    if seed % 10:
        item["addedAt"] = 1704067200 + seed * 3600
    if seed % 2:
        item["studio"] = f"Studio {seed % 9}"
    if seed % 11:
        item["thumb"] = f"/library/metadata/{seed}/thumb/1700000000"
    if seed % 4 != 1:
        item["art"] = f"/library/metadata/{seed}/art/1700000000"
    roles = _roles(seed)
    if roles:
        item["Role"] = roles
    if seed % 3 == 0:
        item["Director"] = [{"tag": f"Director {seed % 13}"}, {"name": "No Tag"}]
    guids = _guids(seed)
    if guids:
        item["Guid"] = guids
    return item


def _media(seed: int, path: str) -> list[dict]:
    if seed % 13 == 0:
        return []
    media: dict = {"bitrate": 1000 + seed * 7, "Part": [{"file": path}]}
    container = _CONTAINERS[seed % len(_CONTAINERS)]
    if container is not None:
        media["container"] = container
    return [media]


def _movie(section: str, index: int, scenario: str) -> dict | None:
    seed = _h(f"movie:{section}:{index}") % 10000
    if scenario == "changed" and index % 11 == 0:
        return None
    rating_key = f"{section}{index:04d}"
    title = f"Movie {section}-{index}"
    if index % 17 == 0:
        title = f"Película {index} · Edición"
    if scenario == "changed" and index % 7 == 0:
        title = f"{title} (Remastered)"
    item = {"ratingKey": rating_key, "type": "movie", "title": title, **_common(seed)}
    if index % 5 == 0:
        item["originalTitle"] = f"Original {index}"
    if seed % 6:
        item["duration"] = 3_600_000 + seed * 1000
    if scenario == "changed" and index % 9 == 0:
        item["Genre"] = [{"tag": "Western"}]
    item["Media"] = _media(seed, f"/media/movies/{rating_key}.mkv")
    if not item["Media"]:
        del item["Media"]
    return item


def _movies(section: str, scenario: str) -> list[dict]:
    count = MOVIES_PER_SECTION[section] + (6 if scenario == "changed" else 0)
    return [
        movie
        for index in range(1, count + 1)
        if (movie := _movie(section, index, scenario))
    ]


def _show(index: int) -> dict:
    seed = _h(f"show:{index}") % 10000
    return {
        "ratingKey": f"9{index:03d}",
        "type": "show",
        "title": f"Show {index}",
        **_common(seed),
    }


def _shows(scenario: str) -> list[dict]:
    count = SHOW_COUNT + (2 if scenario == "changed" else 0)
    return [
        _show(index)
        for index in range(1, count + 1)
        if not (scenario == "changed" and index == 5)
    ]


def _show_index(rating_key: str) -> int | None:
    if len(rating_key) == 4 and rating_key.startswith("9") and rating_key.isdigit():
        return int(rating_key[1:])
    return None


def _season_count(show: int, scenario: str) -> int:
    count = 1 + show % 3
    return count + 1 if scenario == "changed" and show % 4 == 0 else count


def _seasons(show: int, scenario: str) -> list[dict]:
    seasons = []
    for number in range(1, _season_count(show, scenario) + 1):
        season = {
            "ratingKey": f"8{show:03d}{number:02d}",
            "type": "season",
            "title": f"Season {number}",
            "index": number,
            "parentRatingKey": f"9{show:03d}",
        }
        if show % 6 == 0 and number == 1:
            del season["index"]
            season["title"] = "Specials"
        if number % 2:
            season["thumb"] = f"/library/metadata/8{show:03d}{number:02d}/thumb"
        seasons.append(season)
    return seasons


def _episodes(show: int, number: int, scenario: str) -> list[dict]:
    count = 2 + (show + number) % 4
    if scenario == "changed" and show % 3 == 0:
        count += 1
    episodes = []
    for episode in range(1, count + 1):
        if scenario == "changed" and show % 5 == 1 and episode == 2:
            continue
        seed = _h(f"episode:{show}:{number}:{episode}") % 10000
        rating_key = f"7{show:03d}{number:02d}{episode:02d}"
        item = {
            "ratingKey": rating_key,
            "type": "episode",
            "title": f"Episode {episode}" if seed % 4 else "",
            "index": episode,
            "parentIndex": number,
            **_common(seed),
        }
        if seed % 5:
            item["duration"] = 1_200_000 + seed * 100
        if seed % 7 == 0:
            del item["index"]
        item["Media"] = _media(seed, f"/media/tv/{show}/{number}/{episode}.mkv")
        if not item["Media"]:
            del item["Media"]
        episodes.append(item)
    return episodes


def _container(items: list[dict]) -> dict:
    return {"MediaContainer": {"size": len(items), "Metadata": items}}


def respond(scenario: str, path: str) -> tuple[int, dict]:
    """The status and body Plex answers ``GET {path}`` with."""
    parts = [part for part in path.strip("/").split("/") if part]
    if parts == ["library", "sections"]:
        return 200, {"MediaContainer": {"size": len(SECTIONS), "Directory": SECTIONS}}

    if len(parts) == 4 and parts[:2] == ["library", "sections"] and parts[3] == "all":
        section = parts[2]
        if scenario == "down" and section == "1":
            return 500, {"error": "section unavailable"}
        if section in MOVIES_PER_SECTION:
            return 200, _container(_movies(section, scenario))
        if section == "2":
            return 200, _container(_shows(scenario))
        return 200, _container([])

    if len(parts) >= 3 and parts[:2] == ["library", "metadata"]:
        key = parts[2]
        show = _show_index(key)
        if len(parts) == 3:
            if show is not None and any(
                item["ratingKey"] == key for item in _shows(scenario)
            ):
                if scenario == "flaky" and show == 2:
                    return 500, {"error": "details unavailable"}
                return 200, _container([_show(show)])
            return 404, {"error": "not found"}
        if parts[3] == "children" and show is not None:
            if scenario == "flaky" and show == 3:
                return 500, {"error": "seasons unavailable"}
            return 200, _container(_seasons(show, scenario))
        if parts[3] == "children" and len(key) == 6 and key.startswith("8"):
            show, number = int(key[1:4]), int(key[4:6])
            if scenario == "flaky" and show == 4 and number == 1:
                return 500, {"error": "episodes unavailable"}
            return 200, _container(_episodes(show, number, scenario))
        if parts[3] == "allLeaves" and show is not None:
            leaves = [
                episode
                for season in _seasons(show, scenario)
                for episode in _episodes(show, int(season["ratingKey"][4:6]), scenario)
            ]
            return 200, _container(leaves)

    return 404, {"error": "not found"}
