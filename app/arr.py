"""
Parity Radarr/Sonarr: deterministic stand-ins for the Arr v3 endpoints m3u-editor's content
requests call (lookup, library check, add, episodes and the download queue).

The editor's Xtream API content request actions are checked against its Rust port by running
both against the same integrations. Each integration's URL is ``/arr/{scenario}`` here, with
the scenario one of:

``radarr``    a Radarr whose library has TMDB 1002 (and 2001/2002 queued)
``radarr-b``  another Radarr, whose library has TMDB 1001 instead
``sonarr``    a Sonarr whose library has TVDB 3001, 4001 and 4002, with their episodes

Every request must send ``X-Api-Key: parity-arr-key`` (the key the fixtures store encrypted),
or it gets a 401. A lookup whose term contains ``blackout`` fails on every scenario, and one
containing ``outage`` fails on ``radarr-b`` only, so searches can be partial or unavailable.
Adding a title whose name starts with ``Reject`` fails with Radarr's validation error shape.

Nothing is stored: an add answers as the Arr would, and the library never changes.
"""

from __future__ import annotations

API_KEY = "parity-arr-key"

RADARR_LIBRARY = {"radarr": {1002: 55}, "radarr-b": {1001: 77}}
SONARR_LIBRARY = {3001: 31, 4001: 41, 4002: 42}

# seriesId -> [(season, episode, hasFile)]
EPISODES = {
    31: [(0, 1, True), (1, 1, True), (1, 2, True), (1, 2, False), (2, 1, False)],
    41: [(1, 1, True), (1, 2, False), (2, 1, False)],
    42: [(1, 1, True), (2, 1, False)],
}

# TMDB ids a lookup doesn't find
MISSING = {9404}


def _movie(tmdb_id: int, scenario: str) -> dict:
    movie = {
        "tmdbId": tmdb_id,
        "title": "Reject Me" if tmdb_id == 1007 else f"Movie {tmdb_id} - café",
        "titleSlug": f"movie-{tmdb_id}",
        "year": 2000 + tmdb_id % 20,
        "overview": f"Overview {tmdb_id}" if tmdb_id % 3 else "",
        "remotePoster": f"http://arr.test/poster/{tmdb_id}.jpg",
        "images": [
            {
                "coverType": "poster",
                "remoteUrl": f"http://arr.test/poster/{tmdb_id}.jpg",
            },
            {
                "coverType": "fanart",
                "remoteUrl": f"http://arr.test/fanart/{tmdb_id}.jpg",
            },
        ]
        if tmdb_id % 2
        else [{"coverType": "poster"}],
        "runtime": 0 if tmdb_id == 1003 else 90 + tmdb_id % 40,
        "genres": ["Drama", "Comedy"] if tmdb_id % 2 else [],
        "certification": "PG-13" if tmdb_id % 2 else None,
        "ratings": {
            1001: {
                "imdb": {"value": 7.25, "votes": "1200"},
                "tmdb": {"value": 6.1, "votes": 30},
            },
            1002: {"imdb": {"value": 0}, "tmdb": {"value": "6.45", "votes": 9}},
        }.get(tmdb_id, {}),
    }
    library_id = RADARR_LIBRARY.get(scenario, {}).get(tmdb_id)
    if library_id is not None:
        movie["id"] = library_id
        movie["hasFile"] = True
    return movie


def _series(tvdb_id: int) -> dict:
    series = {
        "tvdbId": tvdb_id,
        "title": f"Series {tvdb_id}",
        "titleSlug": f"series-{tvdb_id}",
        "year": None if tvdb_id == 3003 else 2010 + tvdb_id % 10,
        "overview": f"Series overview {tvdb_id}",
        "remotePoster": None,
        "images": [
            {
                "coverType": "fanart",
                "remoteUrl": f"http://arr.test/sfanart/{tvdb_id}.jpg",
            }
        ],
        "seasons": [
            {
                "seasonNumber": 2,
                "statistics": {"episodeCount": 10, "episodeFileCount": 3},
            },
            {
                "seasonNumber": 0,
                "statistics": {"episodeCount": 2, "episodeFileCount": 0},
            },
            {"seasonNumber": 1, "statistics": {"episodeCount": 8}},
            {"seasonNumber": "1", "statistics": {"episodeCount": 99}},
            {"seasonNumber": "x"},
            {"seasonNumber": -1},
            {"seasonNumber": 3},
        ],
        "genres": ["Drama"],
        "runtime": 45,
        "certification": "TV-14",
        "ratings": {"value": 8.46, "votes": 120} if tvdb_id % 2 else {"value": 0},
        "network": "Parity TV",
    }
    if tvdb_id in SONARR_LIBRARY:
        series["id"] = SONARR_LIBRARY[tvdb_id]
    return series


def _lookup(scenario: str, term: str) -> tuple[int, object]:
    if "blackout" in term or ("outage" in term and scenario == "radarr-b"):
        return 500, {"message": "Indexer unavailable"}
    if scenario == "sonarr":
        if term.startswith("tvdb:"):
            tvdb_id = int(term[5:] or 0)
            return 200, [] if tvdb_id in MISSING else [_series(tvdb_id)]
        return 200, [
            _series(3001),
            {"title": "No TVDB id"},
            _series(3002),
            _series(3003),
        ]
    if term.startswith("tmdb:"):
        tmdb_id = int(term[5:] or 0)
        return 200, [] if tmdb_id in MISSING else [_movie(tmdb_id, scenario)]
    found = [
        _movie(1001, scenario),
        {"title": "No TMDB id", "tmdbId": 0},
        _movie(1002, scenario),
    ]
    if scenario == "radarr":
        found.append(_movie(1003, scenario))
    return 200, found


def _queue(scenario: str) -> dict:
    if scenario == "sonarr":
        records = [
            {
                "id": 11,
                "series": {"tvdbId": 4001, "title": "Season Show"},
                "episode": {"seasonNumber": 1, "episodeNumber": 2, "title": "Two"},
                "status": "completed",
                "trackedDownloadState": "imported",
                "size": 100,
                "sizeleft": 0,
                "protocol": "usenet",
            },
            {
                "id": 12,
                "series": {"tvdbId": 4002, "title": "Partial Show"},
                "status": "completed",
                "trackedDownloadState": "imported",
                "size": 100,
                "sizeleft": 0,
            },
        ]
    elif scenario == "radarr":
        records = [
            {
                "id": 1,
                "movie": {"tmdbId": 2001, "title": "Queued Movie"},
                "status": "downloading",
                "size": 4000,
                "sizeleft": 1000,
                "timeleft": "00:12:00",
                "quality": {"quality": {"name": "Bluray-1080p"}},
                "protocol": "usenet",
                "trackedDownloadState": "downloading",
            },
            {
                "id": 2,
                "movie": {"tmdbId": 2002, "title": "Imported Movie"},
                "status": "completed",
                "size": "3000",
                "sizeleft": 0,
                "trackedDownloadState": "imported",
                "protocol": "torrent",
            },
            {"id": 3, "title": "  LOOSE Title ", "status": "paused", "size": 0},
            {
                "id": 4,
                "movie": {"tmdbId": 2006, "title": "Thirds"},
                "status": "queued",
                "size": 3,
                "sizeleft": 1,
            },
        ]
    else:
        records = []
    return {"page": 1, "totalRecords": len(records), "records": records}


def respond(
    scenario: str,
    method: str,
    path: str,
    query: dict[str, str],
    headers: dict[str, str],
    body: object,
) -> tuple[int, object]:
    """The Arr's status and JSON answer to one request."""
    if headers.get("x-api-key") != API_KEY:
        return 401, {"message": "Unauthorized"}
    path = path.strip("/")
    if method == "GET" and path in ("movie/lookup", "series/lookup"):
        return _lookup(scenario, query.get("term", ""))
    if method == "GET" and path == "movie":
        library_id = RADARR_LIBRARY.get(scenario, {}).get(int(query.get("tmdbId") or 0))
        return 200, [] if library_id is None else [{"id": library_id, "hasFile": True}]
    if method == "GET" and path == "episode":
        episodes = EPISODES.get(int(query.get("seriesId") or 0), [])
        return 200, [
            {
                "id": index + 1,
                "seasonNumber": season,
                "episodeNumber": number,
                "hasFile": has_file,
            }
            for index, (season, number, has_file) in enumerate(episodes)
        ]
    if method == "GET" and path == "queue":
        return 200, _queue(scenario)
    if method == "POST" and path in ("movie", "series"):
        body = body if isinstance(body, dict) else {}
        if str(body.get("title") or "").startswith("Reject"):
            return 400, [
                {"propertyName": "Title", "errorMessage": "Rejected by parity"}
            ]
        return 201, {**body, "id": 900}
    return 404, {"message": "NotFound"}
