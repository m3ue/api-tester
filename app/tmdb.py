"""
Parity TMDB: a deterministic stand-in for the TMDB API endpoints m3u-editor's lookups read.

m3u-editor's TMDB lookup (``FetchTmdbIds``) is checked against its Rust worker port by running
both against the same catalog in two database copies and comparing every row they write. Both
sides point their TMDB base URL at ``/tmdb/3`` here (any API key is accepted).

Everything is derived from a CRC32 of the query or id (no randomness, no clock), so the same
request always gets the same answer. The answers carry the shapes the lookup must handle:
searches with no, one or several results (a later year first, an upper-cased title, an undated
result), movies that 404, empty overviews and genres, missing posters and IMDb ids, cast with
and without profile images, several directors, certifications to trim, logos in several
languages, seasons appended to the details call (season 3 is never appended, so it is fetched
on its own), episodes without stills, ratings or runtimes, and non-ASCII text.

The list endpoints Dynamic Groups read (trending, popular, now playing, upcoming, discover) page
through ids in ``LIST_ID_BASE`` .. ``LIST_ID_BASE + LIST_ID_SPAN - 1``, repeating some across pages,
and discover reports a different page count per filter, so paging stops early for some rules.
"""

from __future__ import annotations

import re
import zlib


def _hash(text: str) -> int:
    return zlib.crc32(text.encode())


def _details(kind: str, tmdb_id: int, language: str) -> dict:
    seed = _hash(f"{kind}{tmdb_id}")
    title_key = "title" if kind == "movie" else "name"
    details = {
        "id": tmdb_id,
        title_key: f"Title {tmdb_id}",
        "original_" + title_key: f"Original {tmdb_id}",
        "overview": "" if seed % 6 == 0 else f"Overview {tmdb_id} - café ({language})",
        "poster_path": None if seed % 5 == 0 else f"/p{tmdb_id}.jpg",
        "backdrop_path": f"/b{tmdb_id}.jpg",
        "genres": [{"id": 1, "name": "Drama"}, {"id": 2, "name": "Sci-Fi"}]
        if seed % 3
        else [],
        "vote_average": round((seed % 90) / 10, 1),
        "vote_count": seed % 5000,
        "credits": {
            "cast": [
                {
                    "id": index,
                    "name": f"Actor {index}",
                    "character": f"Role {index}",
                    "profile_path": f"/a{index}.jpg" if index % 2 else None,
                }
                for index in range(seed % 18)
            ],
            "crew": [
                {"job": "Director", "name": "Dir A"},
                {"job": "Writer", "name": "W"},
                {"job": "Director", "name": "Dir B"},
            ]
            if seed % 4
            else [],
        },
        "videos": {
            "results": [
                {"site": "YouTube", "type": "Teaser", "key": "teaser"},
                {"site": "YouTube", "type": "Trailer", "key": f"t{tmdb_id}"},
            ]
        },
        "images": {
            "logos": [
                {"file_path": "/l_en.svg", "iso_639_1": "en", "vote_average": 5.0},
                {"file_path": "/l_fr.png", "iso_639_1": "fr", "vote_average": 9.0},
                {"file_path": "/l_xx.png", "iso_639_1": None, "vote_average": 10},
            ]
        },
        "recommendations": {
            "results": [
                {
                    "id": tmdb_id + index,
                    title_key: f"Rec {index}",
                    "poster_path": f"/r{index}.jpg",
                }
                for index in range(1, 14)
            ]
        },
        "external_ids": {"imdb_id": f"tt{tmdb_id:07d}", "tvdb_id": tmdb_id * 3},
    }
    if kind == "movie":
        details.update(
            {
                "imdb_id": None if seed % 7 == 0 else f"tt{tmdb_id:07d}",
                "release_date": f"{1990 + seed % 30}-05-01",
                "runtime": seed % 180,
                "release_dates": {
                    "results": [
                        {
                            "iso_3166_1": "US",
                            "release_dates": [
                                {"type": 4, "certification": "PG"},
                                {"type": 3, "certification": " R "},
                                {"type": 1, "certification": ""},
                            ],
                        }
                    ]
                },
                "production_companies": [
                    {"id": 7, "name": "Studio", "logo_path": "/s.png"},
                    {"id": None, "name": "x"},
                ],
            }
        )
    else:
        details.update(
            {
                "first_air_date": f"{1995 + seed % 25}-09-01",
                "status": "Ended",
                "number_of_seasons": 2,
                "content_ratings": {
                    "results": [{"iso_3166_1": "US", "rating": "TV-14"}]
                },
                "networks": [{"id": 49, "name": "HBO", "logo_path": None}],
                "seasons": [
                    {"season_number": number, "id": tmdb_id * 10 + number}
                    for number in range(0, 4)
                ],
            }
        )
    return details


def _season(tmdb_id: int, number: int) -> dict:
    return {
        "id": tmdb_id * 10 + number,
        "season_number": number,
        "name": f"Season {number}",
        "poster_path": f"/s{number}.jpg",
        "air_date": "2001-01-01",
        "videos": {
            "results": [{"site": "YouTube", "type": "Trailer", "key": f"st{number}"}]
        },
        "episodes": [
            {
                "id": tmdb_id * 1000 + number * 50 + episode,
                "episode_number": episode,
                "name": f"Ep {episode} name",
                "overview": "" if episode == 2 else f"Ep {episode} plot",
                "air_date": f"2001-0{episode}-01",
                "still_path": f"/e{episode}.jpg" if episode != 3 else None,
                "vote_average": 7.5 if episode % 2 else 0,
                "vote_count": episode,
                "runtime": 42 if episode != 1 else None,
            }
            for episode in range(1, 5)
        ],
    }


def _search(kind: str, query: str, year: str | None, language: str) -> list[dict]:
    seed = _hash(query + language)
    if seed % 6 == 0:
        return []
    title_key = "title" if kind == "movie" else "name"
    date_key = "release_date" if kind == "movie" else "first_air_date"
    base = 100000 + _hash(query) % 800000
    release_year = int(year) if year else 2000 + seed % 20
    return [
        {
            "id": base + 1,
            title_key: query.title() + " II",
            "original_" + title_key: query,
            date_key: f"{release_year - 1}-01-01",
            "popularity": seed % 200,
        },
        {
            "id": base,
            title_key: query if seed % 3 else query.upper() + " Reloaded",
            date_key: f"{release_year}-06-01",
            "popularity": 30.5,
        },
        {
            "id": base + 2,
            title_key: "Completely Different",
            date_key: "",
            "popularity": 999,
        },
    ][: 1 + seed % 3]


LIST_ID_BASE = 900000
LIST_ID_SPAN = 80


def _list(kind: str, key: str, page: int, total_pages: int) -> dict:
    title_key = "title" if kind == "movie" else "name"
    date_key = "release_date" if kind == "movie" else "first_air_date"
    results = []
    for index in range(20):
        tmdb_id = LIST_ID_BASE + _hash(f"{key}:{page}:{index}") % LIST_ID_SPAN
        seed = _hash(f"{kind}{tmdb_id}")
        results.append(
            {
                "id": tmdb_id,
                title_key: f"Listed {tmdb_id}",
                date_key: "" if seed % 9 == 0 else f"{1990 + seed % 30}-03-01",
                "overview": f"Listed overview {tmdb_id}",
                "poster_path": None if seed % 5 == 0 else f"/lp{tmdb_id}.jpg",
                "backdrop_path": f"/lb{tmdb_id}.jpg",
                "vote_average": round((seed % 90) / 10, 1),
                "genre_ids": [28, 18] if seed % 2 else [],
            }
        )
    return {
        "page": page,
        "results": results,
        "total_pages": total_pages,
        "total_results": total_pages * 20,
    }


def respond(path: str, query: dict[str, str]) -> tuple[int, dict]:
    """The status and body TMDB would answer ``GET /3/{path}`` with."""
    path = "/" + path.strip("/")
    language = query.get("language", "en-US")

    page = int(query.get("page", "1") or 1)
    match = re.match(r"^/trending/(movie|tv)/(day|week)$", path)
    if match:
        return 200, _list(
            match.group(1), f"trending:{match.group(1)}:{match.group(2)}", page, 500
        )

    match = re.match(r"^/(movie|tv)/(popular|now_playing|upcoming)$", path)
    if match:
        return 200, _list(
            match.group(1), f"{match.group(2)}:{match.group(1)}", page, 500
        )

    match = re.match(r"^/discover/(movie|tv)$", path)
    if match:
        filters = "&".join(
            f"{name}={value}"
            for name, value in sorted(query.items())
            if name.startswith("with_") or name == "watch_region"
        )
        return 200, _list(
            match.group(1),
            f"discover:{match.group(1)}:{filters}",
            page,
            1 + _hash(filters) % 4,
        )

    # The genre lists genre reclassify routes items by: a padded name, one lower-cased
    if path == "/genre/movie/list":
        return 200, {
            "genres": [
                {"id": 28, "name": "Action"},
                {"id": 35, "name": "Comedy"},
                {"id": 18, "name": " Drama "},
                {"id": 878, "name": "Science Fiction"},
                {"id": 99, "name": "documentary"},
            ]
        }
    if path == "/genre/tv/list":
        return 200, {
            "genres": [
                {"id": 10759, "name": "Action & Adventure"},
                {"id": 16, "name": "Animation"},
                {"id": 10762, "name": "Kids"},
                {"id": 18, "name": "Drama"},
            ]
        }

    match = re.match(r"^/search/(movie|tv)$", path)
    if match:
        year = query.get("year") or query.get("first_air_date_year")
        return 200, {
            "results": _search(match.group(1), query.get("query", ""), year, language)
        }

    match = re.match(r"^/(movie|tv)/(\d+)/external_ids$", path)
    if match:
        tmdb_id = int(match.group(2))
        return 200, {
            "imdb_id": f"tt{tmdb_id:07d}" if tmdb_id % 4 else None,
            "tvdb_id": tmdb_id * 3,
        }

    match = re.match(r"^/(movie|tv)/(\d+)/alternative_titles$", path)
    if match:
        tmdb_id = int(match.group(2))
        key = "results" if match.group(1) == "tv" else "titles"
        return 200, {
            key: [
                {"title": f"Alt {tmdb_id}", "iso_3166_1": "DE"},
                {"title": "", "iso_3166_1": "FR"},
            ]
        }

    match = re.match(r"^/(movie|tv)/(\d+)$", path)
    if match:
        kind, tmdb_id = match.group(1), int(match.group(2))
        if kind == "movie" and tmdb_id % 7 == 0:
            return 404, {
                "status_code": 34,
                "status_message": "The resource you requested could not be found.",
            }
        details = _details(kind, tmdb_id, language)
        for part in query.get("append_to_response", "").split(","):
            season_match = re.match(r"^season/(\d+)(/videos)?$", part)
            if season_match:
                number = int(season_match.group(1))
                if number == 3:
                    continue
                season = _season(tmdb_id, number)
                details[part] = season["videos"] if season_match.group(2) else season
        return 200, details

    match = re.match(r"^/tv/(\d+)/season/(\d+)$", path)
    if match:
        return 200, _season(int(match.group(1)), int(match.group(2)))

    return 404, {
        "status_code": 34,
        "status_message": "The resource you requested could not be found.",
    }
