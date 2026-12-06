"""
Parity media server: a deterministic Emby/Jellyfin API for backend testing.

m3u-editor's media server sync (``SyncMediaServer``) is checked against its Rust worker port
by syncing the same library into two database copies and comparing every row. This module
answers the Emby/Jellyfin endpoints the sync reads (at the server root, since an integration
is only a host and port). The API key names the scenario, ``parity-{scenario}``, sent as
``X-Emby-Token``, ``api_key``/``ApiKey`` or a ``MediaBrowser Token=`` Authorization header:

- ``base``: a movie library (paged past one 200-item page), a TV library and a mixed one.
- ``changed``: the same server a sync later: removed, renamed, re-genred and added movies,
  a removed series, changed episode lists.
- ``flaky``: the base library, with one series' seasons and one series' episodes failing
  (HTTP 500), so the sync keeps that content type's stale rows.

Everything is derived from item indexes (no randomness, no clock). The items carry the shapes
the sync must handle: missing or empty genres, people with and without images, empty provider
ids, the .NET ``0001-01-01`` date placeholder, upper-case and missing containers, a production
location given as a string, logos on some items, seasons without an index number.
"""

from __future__ import annotations

import zlib

TOKEN_PREFIX = "parity-"
SCENARIOS = ("base", "changed", "flaky")

MOVIE_COUNT = 460
SERIES_COUNT = 36

LIBRARIES = [
    {
        "ItemId": "lib-movies",
        "Name": "Movies",
        "CollectionType": "movies",
        "Locations": ["/media/movies"],
    },
    {
        "ItemId": "lib-shows",
        "Name": "TV Shows",
        "CollectionType": "tvshows",
        "Locations": ["/media/tv"],
    },
    {"ItemId": "lib-mixed", "Name": "Home Videos", "Locations": ["/media/home"]},
]

_GENRES = [
    "Action",
    "Comedy",
    "Drama",
    "Sci-Fi",
    "Documentary",
    "Animation",
    "Thriller",
]
_CONTAINERS = ["mkv", "MP4", "ts", None, "avi"]
_RATINGS = ["PG-13", "R", "TV-MA", None, "G"]


def _h(value: str) -> int:
    return zlib.crc32(value.encode())


def scenario(headers: dict[str, str], query: dict[str, str]) -> str | None:
    """The scenario the request's token names, or None for an unknown token."""
    tokens = [headers.get("x-emby-token"), query.get("api_key"), query.get("ApiKey")]
    authorization = headers.get("authorization", "")
    if 'Token="' in authorization:
        tokens.append(authorization.split('Token="', 1)[1].split('"', 1)[0])
    for token in tokens:
        if (
            token
            and token.startswith(TOKEN_PREFIX)
            and token.removeprefix(TOKEN_PREFIX) in SCENARIOS
        ):
            return token.removeprefix(TOKEN_PREFIX)
    return None


def _people(seed: int) -> list[dict]:
    people = []
    for index in range(seed % 5):
        person = {
            "Name": f"Actor {(seed + index) % 97}",
            "Id": f"p{(seed + index) % 97}",
            "Type": "Actor",
            "Role": f"Role {index}" if index % 2 == 0 else None,
        }
        if person["Role"] is None:
            del person["Role"]
        if (seed + index) % 3 == 0:
            person["PrimaryImageTag"] = f"tag{index}"
        if (seed + index) % 7 == 0:
            person["Name"] = ""
        people.append(person)
    if seed % 4 != 0:
        people.append(
            {"Name": f"Director {seed % 13}", "Id": f"d{seed % 13}", "Type": "Director"}
        )
    return people


def _date(seed: int) -> str:
    if seed % 17 == 0:
        return "0001-01-01T00:00:00.0000000Z"
    day = 1 + seed % 28
    return f"20{10 + seed % 14:02d}-{1 + seed % 12:02d}-{day:02d}T{seed % 24:02d}:30:00.0000000Z"


def _movie(index: int, scenario: str) -> dict:
    seed = _h(f"movie-{index}")
    genres = (
        []
        if index % 23 == 0
        else [
            _GENRES[(index + offset) % len(_GENRES)] for offset in range(1 + index % 3)
        ]
    )
    if scenario == "changed" and index % 10 == 0:
        genres = ["Western"]
    name = f"Parity Movie {index}"
    if scenario == "changed" and index % 9 == 0:
        name = f"Parity Movie {index} (Remastered)"
    movie: dict = {
        "Id": f"m{index:04x}",
        "Name": name,
        "Type": "Movie",
        "Genres": genres,
        "Overview": "" if index % 11 == 0 else f"Overview of movie {index}.",
        "CommunityRating": None if index % 8 == 0 else round(5 + (seed % 50) / 10, 1),
        "ProductionYear": 1990 + index % 34,
        "RunTimeTicks": 0
        if index % 19 == 0
        else (5400 + seed % 3600) * 10_000_000 + seed % 9_999_999,
        "People": _people(seed),
        "PremiereDate": _date(seed),
        "DateCreated": _date(seed + 1),
        "ProviderIds": {
            "Tmdb": "" if index % 13 == 0 else str(1000 + index),
            "Imdb": f"tt{1000000 + index}",
        },
        "Studios": [{"Name": f"Studio {seed % 6}"}] if index % 5 else [],
        "ProductionLocations": "United States"
        if index % 29 == 0
        else (["Canada", "France"] if index % 3 == 0 else []),
        "ImageTags": {"Primary": "p", **({"Logo": "l"} if index % 4 == 0 else {})},
    }
    if index % 6:
        movie["OriginalTitle"] = f"Original {index}"
    if movie["CommunityRating"] is None:
        del movie["CommunityRating"]
    if index % 21 == 0:
        movie["OfficialRating"] = _RATINGS[index % len(_RATINGS)]
    container = _CONTAINERS[index % len(_CONTAINERS)]
    movie["MediaSources"] = (
        []
        if container is None
        else [{"Container": container, "Bitrate": 4_000_000 + seed % 1000}]
    )
    return movie


def movies(scenario: str, library: str | None) -> list[dict]:
    if library not in (None, "lib-movies", "lib-mixed"):
        return []
    indexes = (
        range(MOVIE_COUNT)
        if library != "lib-mixed"
        else range(MOVIE_COUNT, MOVIE_COUNT + 12)
    )
    if library is None:
        indexes = range(MOVIE_COUNT + 12)
    items = [
        _movie(index, scenario)
        for index in indexes
        if not (scenario == "changed" and index % 15 == 7)
    ]
    if scenario == "changed" and library in (None, "lib-movies"):
        items += [
            _movie(index, scenario)
            for index in range(MOVIE_COUNT + 100, MOVIE_COUNT + 120)
        ]
    return items


def _series_item(index: int) -> dict:
    seed = _h(f"series-{index}")
    item: dict = {
        "Id": f"s{index:03x}",
        "Name": f"Parity Show {index}",
        "Type": "Series",
        "Genres": []
        if index % 9 == 0
        else [_GENRES[index % len(_GENRES)], _GENRES[(index + 2) % len(_GENRES)]],
        "Overview": f"About show {index}." if index % 5 else "",
        "CommunityRating": round(6 + (seed % 40) / 10, 1),
        "OfficialRating": _RATINGS[index % len(_RATINGS)],
        "ProductionYear": 2000 + index % 24,
        "ImageTags": {"Primary": "p"},
    }
    if index % 7 == 0:
        del item["CommunityRating"]
    return item


def series(scenario: str, library: str | None) -> list[dict]:
    if library not in (None, "lib-shows", "lib-mixed"):
        return []
    indexes = (
        range(SERIES_COUNT)
        if library != "lib-mixed"
        else range(SERIES_COUNT, SERIES_COUNT + 2)
    )
    if library is None:
        indexes = range(SERIES_COUNT + 2)
    return [
        _series_item(index)
        for index in indexes
        if not (scenario == "changed" and index == 4)
    ]


def _series_index(series_id: str) -> int | None:
    try:
        return int(series_id.removeprefix("s"), 16)
    except ValueError:
        return None


def series_details(series_id: str) -> dict | None:
    index = _series_index(series_id)
    if index is None or index >= SERIES_COUNT + 2:
        return None
    seed = _h(f"series-{index}")
    details = _series_item(index) | {
        "People": _people(seed),
        "ProviderIds": {
            "Tmdb": str(5000 + index) if index % 4 else "",
            "Tvdb": str(7000 + index),
            "Imdb": f"tt{2000000 + index}",
        },
        "Studios": [{"Name": f"Network {index % 4}"}, {"Name": ""}]
        if index % 3
        else [],
        "ImageTags": {"Primary": "p", **({"Logo": "l"} if index % 2 == 0 else {})},
    }
    if index % 8 != 1:
        details["BackdropImageTags"] = (
            [f"b{index}", "/backdrop.jpg"] if index % 2 else [f"b{index}"]
        )
    if index % 10 == 3:
        details["Directors"] = [f"Showrunner {index}"]
    if index % 6 == 0:
        details["OriginalTitle"] = f"Original Show {index}"
    return details


def seasons(scenario: str, series_id: str) -> tuple[int, dict]:
    index = _series_index(series_id) or 0
    if scenario == "flaky" and index == 5:
        return 500, {}
    count = 1 + index % 3
    items = []
    for number in range(1, count + 1):
        season: dict = {
            "Id": f"{series_id}-s{number}",
            "Name": f"Season {number}",
            "IndexNumber": number,
        }
        if number == 1 and index % 5 == 0:
            season["Overview"] = f"First season of show {index}."
        if number == 2 and index % 11 == 2:
            del season["IndexNumber"]
            del season["Name"]
        items.append(season)
    return 200, {"Items": items, "TotalRecordCount": len(items)}


def episodes(scenario: str, series_id: str, season_id: str | None) -> tuple[int, dict]:
    index = _series_index(series_id) or 0
    if scenario == "flaky" and index == 7:
        return 500, {}
    number = int((season_id or "s1").rsplit("-s", 1)[-1] or 1)
    count = 2 + (index + number) % 4
    if scenario == "changed" and index % 3 == 0:
        count = max(1, count - 1)
    items = []
    for episode in range(1, count + 1):
        seed = _h(f"{series_id}-{number}-{episode}")
        item: dict = {
            "Id": f"{series_id}e{number}x{episode}",
            "Name": f"Episode {episode}" if episode % 4 else None,
            "IndexNumber": episode,
            "Overview": f"Episode {episode} of season {number}." if seed % 3 else None,
            "RunTimeTicks": (1200 + seed % 2400) * 10_000_000,
            "DateCreated": _date(seed),
            "PremiereDate": _date(seed + 5),
            "ProviderIds": {"Tmdb": str(90000 + seed % 1000)}
            if seed % 2
            else {"Tvdb": str(seed % 5000)},
            "CommunityRating": round(5 + (seed % 50) / 10, 1),
        }
        if item["Name"] is None:
            del item["Name"]
        if episode % 3 == 0:
            item["Bitrate"] = 2_000_000 + seed % 1000
        container = _CONTAINERS[(index + episode) % len(_CONTAINERS)]
        item["MediaSources"] = (
            []
            if container is None
            else [{"Container": container, "Bitrate": 3_000_000 + seed % 1000}]
        )
        if scenario == "changed" and index % 3 == 1 and episode == 1:
            item["Name"] = "Renamed Episode"
        items.append(item)
    return 200, {"Items": items, "TotalRecordCount": len(items)}


def items(scenario: str, params: dict[str, str]) -> dict:
    library = params.get("ParentId")
    kind = params.get("IncludeItemTypes")
    listed = (
        movies(scenario, library)
        if kind == "Movie"
        else series(scenario, library)
        if kind == "Series"
        else []
    )
    start = int(params.get("StartIndex", 0))
    limit = int(params.get("Limit", len(listed) or 1))
    return {"Items": listed[start : start + limit], "TotalRecordCount": len(listed)}
