"""
Static mock data for all Xtream API endpoints.

Media sources
-------------
* Live channels -> rotating Apple / Mux / THEOplayer HLS test streams.
* Movies and episodes -> each title's own video: Blender open movies (CC BY)
  and public-domain classics, as HLS from THEOplayer's CDN or direct MP4 from
  Internet Archive (range requests work, so seeking does too).
* Artwork -> self-hosted under /assets/art/ (built by tools/build_art.py from
  Wikimedia Commons, all CC BY or public domain; credits in the README).
  Hotlinking Commons from the app failed intermittently: Wikimedia answers
  bot-like clients with 429 "too many requests", leaving posters blank until a
  later reload.

The catalog is curated newest first: movies, series and episodes are listed in
release order, and `added` timestamps follow the same order so a "Recently
Added" sort agrees with the default one.

Google Storage gtv-videos-bucket returned 403 as of 2026-07 and has been
removed. download.blender.org sits behind a Cloudflare JS challenge a player's
plain GET can't pass, so Blender films come from THEOplayer / Internet Archive.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from app.config import BASE_URL

# ---------------------------------------------------------------------------
# HLS stream pool (all confirmed 200 OK)
# ---------------------------------------------------------------------------

_HLS_APPLE_FHLS = (
    "https://devstreaming-cdn.apple.com/videos/streaming/examples/"
    "img_bipbop_adv_example_fmp4/master.m3u8"
)
_HLS_MUX_PTS = "https://test-streams.mux.dev/pts_shift/master.m3u8"
_HLS_MUX_BBB = "https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8"
_HLS_THEO_BBB = "https://cdn.theoplayer.com/video/big_buck_bunny/big_buck_bunny.m3u8"
_HLS_THEO_ED = "https://cdn.theoplayer.com/video/elephants-dream/playlist.m3u8"

# Pool used for live channels only.
_HLS_POOL = [
    _HLS_APPLE_FHLS,
    _HLS_MUX_PTS,
    _HLS_MUX_BBB,
    _HLS_THEO_BBB,
    _HLS_THEO_ED,
]

LIVE_HLS_URL = _HLS_APPLE_FHLS


def _hls(index: int) -> str:
    return _HLS_POOL[index % len(_HLS_POOL)]


def _archive(item: str, file_name: str) -> str:
    from urllib.parse import quote

    return f"https://archive.org/download/{item}/{quote(file_name)}"


# ---------------------------------------------------------------------------
# Artwork (self-hosted, see tools/build_art.py)
# ---------------------------------------------------------------------------


def art(key: str, kind: str) -> str:
    """URL of a built art file: kind is poster.jpg, backdrop.jpg or logo.png."""
    return f"{BASE_URL}/assets/art/{key}/{kind}"


def _channel_icon(stream_id: str) -> str:
    """Self-hosted, procedurally generated channel logo (see app/icons.py)."""
    return f"{BASE_URL}/assets/channel-icon/{stream_id}.png"


def _duration(seconds: int) -> str:
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

LIVE_CATEGORIES: list[dict] = [
    {"category_id": "1", "category_name": "News", "parent_id": 0},
    {"category_id": "2", "category_name": "Sports", "parent_id": 0},
    {"category_id": "3", "category_name": "Entertainment", "parent_id": 0},
    {"category_id": "6", "category_name": "Movies", "parent_id": 0},
    {"category_id": "4", "category_name": "Kids", "parent_id": 0},
    {"category_id": "5", "category_name": "Documentary", "parent_id": 0},
]

VOD_CATEGORIES: list[dict] = [
    {"category_id": "11", "category_name": "Animation", "parent_id": 0},
    {"category_id": "14", "category_name": "Classic Cinema", "parent_id": 0},
    {"category_id": "10", "category_name": "Action", "parent_id": 0},
    {"category_id": "16", "category_name": "Comedy", "parent_id": 0},
    {"category_id": "13", "category_name": "Sci-Fi", "parent_id": 0},
    {"category_id": "15", "category_name": "Horror", "parent_id": 0},
    {"category_id": "12", "category_name": "Short Films", "parent_id": 0},
]

SERIES_CATEGORIES: list[dict] = [
    {"category_id": "22", "category_name": "Animation", "parent_id": 0},
    {"category_id": "21", "category_name": "Comedy", "parent_id": 0},
    {"category_id": "20", "category_name": "Collections", "parent_id": 0},
]


# ---------------------------------------------------------------------------
# Live streams
# ---------------------------------------------------------------------------


def _live(
    num: int, stream_id: str, name: str, epg_id: str, category: str, source: int
) -> dict:
    return {
        "num": num,
        "name": name,
        "stream_type": "live",
        "stream_id": stream_id,
        "stream_icon": _channel_icon(stream_id),
        "epg_channel_id": epg_id,
        "added": "1700000000",
        "category_id": category,
        "category_ids": [int(category)],
        "tv_archive": 0,
        "tv_archive_duration": 0,
        "custom_sid": epg_id.removeprefix("demo.").replace(".", "-"),
        "thumbnail": _channel_icon(stream_id),
        "direct_source": _hls(source),
    }


LIVE_STREAMS: list[dict] = [
    _live(1, "101", "Demo News 24", "demo.news.24", "1", 1),
    _live(2, "102", "World Report", "demo.world.report", "1", 2),
    _live(3, "103", "Business Today", "demo.business.today", "1", 0),
    _live(4, "201", "Demo Sports HD", "demo.sports.hd", "2", 1),
    _live(5, "202", "Sports Extra", "demo.sports.extra", "2", 2),
    _live(6, "301", "Demo Entertainment 1", "demo.entertainment.1", "3", 0),
    _live(7, "302", "Demo Entertainment 2", "demo.entertainment.2", "3", 1),
    _live(8, "303", "Open Movie Channel", "demo.movies.more", "6", 3),
    _live(9, "304", "Classic Cinema", "demo.classic.cinema", "6", 2),
    _live(10, "401", "Kids Zone", "demo.kids.zone", "4", 4),
    _live(11, "501", "Nature & Science", "demo.nature.science", "5", 1),
]

LIVE_STREAMS_BY_ID: dict[str, dict] = {s["stream_id"]: s for s in LIVE_STREAMS}


# ---------------------------------------------------------------------------
# Film catalog
# ---------------------------------------------------------------------------
# One entry per film; movies, series episodes and EPG programmes are all built
# from it. `seconds` is the real runtime of `source`.

FILMS: dict[str, dict] = {
    "charge": {
        "name": "Charge",
        "released": "2022-11-02",
        "seconds": 263,
        "rating": "7.4",
        "age": "PG",
        "genre": "Animation, Short, Action, Sci-Fi",
        "categories": [11, 10, 13, 12],
        "director": "Hjalti Hjalmarsson",
        "cast": "",
        "plot": "In a dystopian, energy-starved world, a desperate old man breaks into a heavily guarded facility to steal a battery, and runs straight into the robot that guards it.",
        "trailer": "",
        "source": _archive(
            "charge-blender-open-movie-1608p", "Charge - Blender Open Movie 1608p.mp4"
        ),
        "ext": "mp4",
        "country": "Netherlands",
    },
    "sprite_fright": {
        "name": "Sprite Fright",
        "released": "2021-10-29",
        "seconds": 629,
        "rating": "7.3",
        "age": "PG-13",
        "genre": "Animation, Short, Horror, Comedy",
        "categories": [11, 15, 16, 12],
        "director": "Matthew Luhn, Hjalti Hjalmarsson",
        "cast": "",
        "plot": "A group of rowdy teenagers on a camping trip in the woods find themselves facing off against the woodland sprites they disturbed.",
        "trailer": "",
        "source": _archive(
            "sprite-fright",
            "Sprite Fright - Open Movie by Blender Studio-804p.mp4",
        ),
        "ext": "mp4",
        "country": "Netherlands",
    },
    "coffee_run": {
        "name": "Coffee Run",
        "released": "2020-05-29",
        "seconds": 139,
        "rating": "7.0",
        "age": "G",
        "genre": "Animation, Short",
        "categories": [11, 12],
        "director": "Hjalti Hjalmarsson",
        "cast": "",
        "plot": "Fueled by caffeine, a young woman runs through the bittersweet memories of her life.",
        "trailer": "",
        "source": _archive("coffee_202209", "coffee.mp4"),
        "ext": "mp4",
        "country": "Netherlands",
    },
    "spring": {
        "name": "Spring",
        "released": "2019-04-04",
        "seconds": 464,
        "rating": "7.6",
        "age": "G",
        "genre": "Animation, Short, Fantasy",
        "categories": [11, 12],
        "director": "Andy Goralczyk",
        "cast": "",
        "plot": "A shepherd girl and her dog face ancient spirits in order to continue the cycle of life.",
        "trailer": "WhWc3b3KhnY",
        "source": _archive(
            "spring_blenderopenmovie", "Spring - Blender Open Movie - YouTube.mp4"
        ),
        "ext": "mp4",
        "country": "Netherlands",
    },
    "hero": {
        "name": "Hero",
        "released": "2018-04-16",
        "seconds": 237,
        "rating": "7.0",
        "age": "PG",
        "genre": "Animation, Short, Action",
        "categories": [11, 10, 12],
        "director": "Daniel Martinez Lara",
        "cast": "",
        "plot": "A hand-drawn duel at the top of a crowded city. Made entirely with Blender's Grease Pencil, mixing 2D drawing and 3D animation.",
        "trailer": "",
        "source": _archive("hero_20260106", "hero.mp4"),
        "ext": "mp4",
        "country": "Spain",
    },
    "glass_half": {
        "name": "Glass Half",
        "released": "2015-12-09",
        "seconds": 193,
        "rating": "6.8",
        "age": "G",
        "genre": "Animation, Short, Comedy",
        "categories": [11, 16, 12],
        "director": "Beorn Leonard",
        "cast": "",
        "plot": "Two art critics in a gallery cannot agree on anything, until their argument starts to spill out of the frames.",
        "trailer": "",
        "source": _archive("GlassHalf1080p", "Glass Half-1080p.mp4"),
        "ext": "mp4",
        "country": "Netherlands",
    },
    "cosmos_laundromat": {
        "name": "Cosmos Laundromat",
        "released": "2015-08-10",
        "seconds": 731,
        "rating": "6.9",
        "age": "PG",
        "genre": "Animation, Short, Comedy, Sci-Fi",
        "categories": [11, 16, 13, 12],
        "director": "Mathieu Auvray",
        "cast": "Pierre Bokma, Reinout Scholten van Aschat",
        "plot": "On a desolate island, a suicidal sheep named Franck meets his fate in a quirky salesman, who offers him the gift of a lifetime.",
        "trailer": "-c5UARdIJnI",
        "source": _archive(
            "CosmosLaundromatFirstCycle", "Cosmos Laundromat - First Cycle (1080p).mp4"
        ),
        "ext": "mp4",
        "country": "Netherlands",
    },
    "tears_of_steel": {
        "name": "Tears of Steel",
        "released": "2012-09-26",
        "seconds": 734,
        "rating": "6.8",
        "age": "PG",
        "genre": "Short, Sci-Fi, Action",
        "categories": [13, 10, 12],
        "director": "Ian Hubert",
        "cast": "Derek de Lint, Sergio Hasselbaink, Rogier Schippers, Vanja Rukavina",
        "plot": "In a future Amsterdam, a group of warriors and scientists attempt to save the world from destructive robots by reliving a painful breakup.",
        "trailer": "R6MlUcmOul8",
        "source": _archive("Tears-of-Steel", "tears_of_steel_1080p.mp4"),
        "ext": "mp4",
        "country": "Netherlands",
    },
    "sintel": {
        "name": "Sintel",
        "released": "2010-09-27",
        "seconds": 888,
        "rating": "7.5",
        "age": "PG",
        "genre": "Animation, Short, Fantasy",
        "categories": [11, 12],
        "director": "Colin Levy",
        "cast": "Halina Reijn, Thom Hoffman",
        "plot": "A lonely young woman, Sintel, helps and befriends a dragon she calls Scales. When he is kidnapped by an adult dragon, she sets out on a dangerous quest to find him.",
        "trailer": "eRsGyueVLvQ",
        "source": _archive("Sintel", "sintel-2048-stereo.mp4"),
        "ext": "mp4",
        "country": "Netherlands",
    },
    "big_buck_bunny": {
        "name": "Big Buck Bunny",
        "released": "2008-04-10",
        "seconds": 596,
        "rating": "7.1",
        "age": "G",
        "genre": "Animation, Short, Comedy",
        "categories": [11, 16, 12],
        "director": "Sacha Goedegebure",
        "cast": "",
        "plot": "A large and lovable rabbit deals with three tiny bullies led by a flying squirrel, who are determined to squelch his happiness.",
        "trailer": "aqz-KE-bpKQ",
        "source": _HLS_THEO_BBB,
        "ext": "m3u8",
        "country": "Netherlands",
    },
    "elephants_dream": {
        "name": "Elephants Dream",
        "released": "2006-03-24",
        "seconds": 654,
        "rating": "6.4",
        "age": "PG",
        "genre": "Animation, Short, Sci-Fi",
        "categories": [11, 13, 12],
        "director": "Bassam Kurdali",
        "cast": "Cas Jansen, Tygo Gernandt",
        "plot": "Two strange characters explore a capricious and seemingly infinite machine. The elder, Proog, acts as a tour guide and protector, while the younger, Emo, is distracted by everything.",
        "trailer": "",
        "source": _HLS_THEO_ED,
        "ext": "m3u8",
        "country": "Netherlands",
    },
    "night_of_the_living_dead": {
        "name": "Night of the Living Dead",
        "released": "1968-10-01",
        "seconds": 5753,
        "rating": "7.5",
        "age": "NR",
        "genre": "Horror, Thriller",
        "categories": [14, 15],
        "director": "George A. Romero",
        "cast": "Duane Jones, Judith O'Dea, Karl Hardman, Marilyn Eastman, Keith Wayne",
        "plot": "A group of strangers barricade themselves in a remote Pennsylvania farmhouse as the recently dead rise and lay siege to it.",
        "trailer": "",
        "source": _archive(
            "Night.Of.The.Living.Dead_1080p", "NightOfTheLivingDead_1080p.mp4"
        ),
        "ext": "mp4",
        "country": "United States",
    },
    "his_girl_friday": {
        "name": "His Girl Friday",
        "released": "1940-01-18",
        "seconds": 5505,
        "rating": "7.4",
        "age": "NR",
        "genre": "Comedy, Romance",
        "categories": [14, 16],
        "director": "Howard Hawks",
        "cast": "Cary Grant, Rosalind Russell, Ralph Bellamy, Gene Lockhart",
        "plot": "A newspaper editor uses every trick in the book to keep his ace reporter and ex-wife from remarrying, and to land one last big story before she goes.",
        "trailer": "",
        "source": _archive("his_girl_friday", "his_girl_friday.mp4"),
        "ext": "mp4",
        "country": "United States",
    },
    "the_general": {
        "name": "The General",
        "released": "1926-12-31",
        "seconds": 4724,
        "rating": "7.9",
        "age": "NR",
        "genre": "Comedy, Action, Adventure",
        "categories": [14, 16, 10],
        "director": "Buster Keaton, Clyde Bruckman",
        "cast": "Buster Keaton, Marion Mack, Glen Cavender, Jim Farley",
        "plot": "When Union spies steal his beloved locomotive, a Southern railroad engineer gives chase, single-handedly, across enemy lines. A silent comedy classic.",
        "trailer": "",
        "source": _archive("The_General_Buster_Keaton", "The_General.mp4"),
        "ext": "mp4",
        "country": "United States",
    },
    "nosferatu": {
        "name": "Nosferatu",
        "released": "1922-03-04",
        "seconds": 5514,
        "rating": "7.6",
        "age": "NR",
        "genre": "Horror, Fantasy",
        "categories": [14, 15],
        "director": "F. W. Murnau",
        "cast": "Max Schreck, Gustav von Wangenheim, Greta Schroder, Alexander Granach",
        "plot": "A real estate agent travels to Transylvania to close a sale with the mysterious Count Orlok, who soon sets his sights on the agent's wife. The silent original vampire film.",
        "trailer": "",
        "source": _archive("Nosferatu1922", "Nosferatu.mp4"),
        "ext": "mp4",
        "country": "Germany",
    },
}

# Stable stream ids: existing ids kept so saved progress / favorites survive.
_FILM_IDS: dict[str, str] = {
    "big_buck_bunny": "1001",
    "elephants_dream": "1002",
    "tears_of_steel": "1003",
    "sintel": "1004",
    "cosmos_laundromat": "1005",
    "spring": "1006",
    "sprite_fright": "1007",
    "coffee_run": "1008",
    "glass_half": "1010",
    "hero": "1011",
    "charge": "1012",
    "night_of_the_living_dead": "1101",
    "his_girl_friday": "1102",
    "the_general": "1103",
    "nosferatu": "1104",
}

# TMDB ids only where they were already published; 0 elsewhere so the app does
# not go looking for extra metadata this server can't supply.
_TMDB_IDS: dict[str, int] = {
    "big_buck_bunny": 10378,
    "elephants_dream": 9761,
    "tears_of_steel": 133701,
    "sintel": 45745,
}


def _newest_first(keys) -> list[str]:
    return sorted(
        keys, key=lambda k: (FILMS[k]["released"], FILMS[k]["name"]), reverse=True
    )


# "added" counts down a day per title from a fixed anchor, newest title first,
# so sorting by Recently Added matches release order.
_ADDED_ANCHOR = int(datetime(2026, 10, 1, tzinfo=timezone.utc).timestamp())
_ORDER = _newest_first(FILMS)
_ADDED: dict[str, str] = {
    key: str(_ADDED_ANCHOR - i * 86400) for i, key in enumerate(_ORDER)
}


def _year(key: str) -> str:
    return FILMS[key]["released"][:4]


def _vod_entry(num: int, key: str) -> dict:
    film = FILMS[key]
    rating = float(film["rating"])
    tmdb_id = _TMDB_IDS.get(key, 0)
    return {
        "num": num,
        "name": film["name"],
        "title": film["name"],
        "year": _year(key),
        "stream_type": "movie",
        "stream_id": _FILM_IDS[key],
        "stream_icon": art(key, "poster.jpg"),
        "rating": film["rating"],
        "rating_5based": round(rating / 2, 2),
        "added": _ADDED[key],
        "category_id": str(film["categories"][0]),
        "category_ids": film["categories"],
        "tmdb": str(tmdb_id),
        "tmdb_id": tmdb_id,
        "container_extension": film["ext"],
        "custom_sid": key.replace("_", "-"),
        "direct_source": film["source"],
    }


def _vod_info(key: str) -> dict:
    film = FILMS[key]
    seconds = film["seconds"]
    return {
        "tmdb_id": _TMDB_IDS.get(key, 0),
        "name": film["name"],
        "o_name": film["name"],
        "cover_big": art(key, "poster.jpg"),
        "movie_image": art(key, "poster.jpg"),
        "clearlogo": art(key, "logo.png"),
        "release_date": film["released"],
        "episode_run_time": max(1, round(seconds / 60)),
        "youtube_trailer": film["trailer"],
        "director": film["director"],
        "actors": film["cast"],
        "cast": film["cast"],
        "description": film["plot"],
        "plot": film["plot"],
        "age": film["age"],
        "mpaa_rating": film["age"],
        "rating_count_kinopoisk": 0,
        "country": film["country"],
        "genre": film["genre"],
        "backdrop_path": [art(key, "backdrop.jpg")],
        "duration_secs": seconds,
        "duration": _duration(seconds),
        "bitrate": 0,
        "rating": film["rating"],
        "releasedate": film["released"],
        "subtitles": [],
        "kinopoisk_url": "",
    }


VOD_STREAMS: list[dict] = [
    _vod_entry(num, key) for num, key in enumerate(_ORDER, start=1)
]
VOD_BY_ID: dict[str, dict] = {v["stream_id"]: v for v in VOD_STREAMS}
VOD_INFO: dict[str, dict] = {_FILM_IDS[key]: _vod_info(key) for key in FILMS}
VOD_KEY_BY_ID: dict[str, str] = {stream_id: key for key, stream_id in _FILM_IDS.items()}

# Fallback for unknown ids on /movie/.
DEFAULT_VOD_SOURCE: str = FILMS["big_buck_bunny"]["source"]


# ---------------------------------------------------------------------------
# Series
# ---------------------------------------------------------------------------
# Episodes reference a film key (Blender collections) or carry their own
# details (Caminandes). Seasons and episodes are listed newest first within a
# series only where that matches how a viewer watches: seasons keep their
# natural 1..n order, as every TV client expects.

_CAMINANDES: dict[str, dict] = {
    "caminandes_1": {
        "title": "Llama Drama",
        "released": "2013-09-27",
        "seconds": 90,
        "plot": "Koro the llama wants to get to the other side of the road. The road has other ideas.",
        "source": _archive("Caminandes1LlamaDrama", "01_llama_drama_1080p.mp4"),
    },
    "caminandes_2": {
        "title": "Gran Dillama",
        "released": "2013-11-22",
        "seconds": 146,
        "plot": "Koro spots a patch of fresh green grass on the far side of a fence, and nothing is going to keep him from it.",
        "source": _archive("Caminandes2GranDillama", "02_gran_dillama_1080p.mp4"),
    },
    "caminandes_3": {
        "title": "Llamigos",
        "released": "2016-01-30",
        "seconds": 150,
        "plot": "In the winter-cold Patagonia, Koro meets Oti, a pesky penguin who stands between him and a juicy red berry.",
        "source": _archive("CaminandesLlamigos", "Caminandes_ Llamigos-1080p.mp4"),
    },
}


def _episode(
    ep_id: int,
    ep_num: int,
    season: int,
    art_key: str,
    title: str,
    plot: str,
    released: str,
    seconds: int,
    source: str,
    ext: str,
    rating: str,
) -> dict:
    return {
        "id": str(ep_id),
        "episode_num": ep_num,
        "title": title,
        "container_extension": ext,
        "info": {
            "release_date": released,
            "plot": plot,
            "duration_secs": seconds,
            "duration": _duration(seconds),
            "movie_image": art(art_key, "backdrop.jpg"),
            "bitrate": 0,
            "rating": rating,
            "season": str(season),
            "tmdb_id": "0",
            "cover_big": art(art_key, "backdrop.jpg"),
        },
        "added": "1700000000",
        "season": season,
        "stream_id": str(ep_id),
        "direct_source": source,
    }


def _film_episode(ep_id: int, ep_num: int, season: int, key: str) -> dict:
    film = FILMS[key]
    return _episode(
        ep_id,
        ep_num,
        season,
        key,
        film["name"],
        film["plot"],
        film["released"],
        film["seconds"],
        film["source"],
        film["ext"],
        film["rating"],
    )


def _season(
    num: int, name: str, overview: str, episodes: list[dict], art_key: str
) -> dict:
    return {
        "name": name,
        "episode_count": len(episodes),
        "overview": overview,
        "air_date": episodes[0]["info"]["release_date"],
        "cover": art(art_key, "poster.jpg"),
        "cover_tmdb": None,
        "season_number": num,
        # Portrait like `cover`: clients (m3u-tv included) prefer cover_big for
        # the season poster, and m3u-editor sends a poster here.
        "cover_big": art(art_key, "poster.jpg"),
        "releaseDate": episodes[0]["info"]["release_date"],
        "duration": str(round(sum(e["info"]["duration_secs"] for e in episodes) / 60)),
    }


def _series_payload(
    series_id: int,
    key: str,
    name: str,
    plot: str,
    genre: str,
    category: str,
    rating: str,
    director: str,
    seasons: list[tuple[str, str, list[dict]]],
    trailer: str = "",
) -> tuple[dict, dict]:
    all_eps = [ep for _, _, eps in seasons for ep in eps]
    first = min(ep["info"]["release_date"] for ep in all_eps)
    last = max(ep["info"]["release_date"] for ep in all_eps)
    runtime = round(
        sum(ep["info"]["duration_secs"] for ep in all_eps) / len(all_eps) / 60
    )
    meta = {
        "name": name,
        "series_id": series_id,
        "cover": art(key, "poster.jpg"),
        "plot": plot,
        "cast": "Various",
        "director": director,
        "genre": genre,
        "releaseDate": first,
        "last_modified": str(
            int(datetime.fromisoformat(last).replace(tzinfo=timezone.utc).timestamp())
        ),
        "rating": rating,
        "rating_5based": round(float(rating) / 2, 2),
        "backdrop_path": [art(key, "backdrop.jpg")],
        "clearlogo": art(key, "logo.png"),
        "tmdb": "0",
        "tmdb_id": 0,
        "youtube_trailer": trailer,
        "episode_run_time": str(max(1, runtime)),
        "category_id": category,
        "category_ids": [int(category)],
    }
    detail = {
        "seasons": [
            _season(num, season_name, overview, eps, key)
            for num, (season_name, overview, eps) in enumerate(seasons, start=1)
        ],
        "episodes": {num: eps for num, (_, _, eps) in enumerate(seasons, start=1)},
        "last_release": last,
    }
    return meta, detail


_SERIES_DEFS = [
    _series_payload(
        2002,
        "series_blender_studio_shorts",
        "Blender Studio Shorts",
        "The newer generation of Blender Studio films: hand-drawn duels, woodland sprites and a desperate battery heist, each made with free and open-source software.",
        "Animation, Short",
        "22",
        "7.3",
        "Various",
        [
            (
                "Season 1",
                "Blender Studio films from 2018 to 2022.",
                [
                    _film_episode(4001, 1, 1, "hero"),
                    _film_episode(4002, 2, 1, "spring"),
                    _film_episode(4003, 3, 1, "coffee_run"),
                    _film_episode(4004, 4, 1, "sprite_fright"),
                    _film_episode(4005, 5, 1, "charge"),
                ],
            )
        ],
    ),
    _series_payload(
        2004,
        "series_caminandes",
        "Caminandes",
        "Koro the llama takes on Patagonia, one stubborn obstacle at a time. A comedy short series from the Blender community.",
        "Animation, Comedy, Family",
        "21",
        "7.2",
        "Pablo Vazquez",
        [
            (
                "Season 1",
                "Koro's first three misadventures.",
                [
                    _episode(
                        6000 + n,
                        n,
                        1,
                        key,
                        ep["title"],
                        ep["plot"],
                        ep["released"],
                        ep["seconds"],
                        ep["source"],
                        "mp4",
                        "7.2",
                    )
                    for n, (key, ep) in enumerate(_CAMINANDES.items(), start=1)
                ],
            )
        ],
    ),
    _series_payload(
        2001,
        "series_blender_open_movies",
        "Blender Open Movies",
        "A curated collection of the short films produced by the Blender Institute using free and open-source software, from the very first open movie onward.",
        "Animation, Short",
        "20",
        "7.8",
        "Various",
        [
            (
                "Season 1 - Early Films",
                "The first Blender open movies, 2006 to 2010.",
                [
                    _film_episode(3001, 1, 1, "elephants_dream"),
                    _film_episode(3002, 2, 1, "big_buck_bunny"),
                    _film_episode(3003, 3, 1, "sintel"),
                ],
            ),
            (
                "Season 2 - 2010s Films",
                "Blender open movies from 2012 to 2015.",
                [
                    _film_episode(3004, 1, 2, "tears_of_steel"),
                    _film_episode(3005, 2, 2, "cosmos_laundromat"),
                    _film_episode(3006, 3, 2, "glass_half"),
                ],
            ),
        ],
        trailer="aqz-KE-bpKQ",
    ),
]

# Newest first by most recent episode.
_SERIES_DEFS.sort(key=lambda pair: pair[1]["last_release"], reverse=True)

SERIES: list[dict] = []
SERIES_INFO: dict[int, dict] = {}
for _num, (_meta, _detail) in enumerate(_SERIES_DEFS, start=1):
    SERIES.append({"num": _num, **_meta})
    SERIES_INFO[_meta["series_id"]] = {
        "seasons": _detail["seasons"],
        "episodes": _detail["episodes"],
    }

SERIES_BY_ID: dict[int, dict] = {s["series_id"]: s for s in SERIES}

# Flat episode lookups (used by the /series/ redirect and progress enrichment).
EPISODE_SOURCES: dict[str, str] = {}
EPISODES_BY_ID: dict[str, dict] = {}
for _sid, _sinfo in SERIES_INFO.items():
    for _season_eps in _sinfo["episodes"].values():
        for _ep_data in _season_eps:
            EPISODE_SOURCES[_ep_data["stream_id"]] = _ep_data["direct_source"]
            EPISODES_BY_ID[_ep_data["stream_id"]] = {**_ep_data, "series_id": _sid}


def release_year(released: str) -> int:
    return date.fromisoformat(released).year


# ---------------------------------------------------------------------------
# Cast, related titles and filmography
# ---------------------------------------------------------------------------
# Person ids are local (9000+); the app passes them back as `person_id` to
# get_actor_filmography. Photos are built by tools/build_art.py (CAST). The
# Blender films credit their characters, pictured as they appear on screen.

PEOPLE: dict[int, dict] = {
    9001: {"name": "Cary Grant", "photo": "cary_grant"},
    9002: {"name": "Rosalind Russell", "photo": "rosalind_russell"},
    9003: {"name": "Ralph Bellamy", "photo": "ralph_bellamy"},
    9004: {"name": "Gene Lockhart", "photo": None},
    9011: {"name": "Buster Keaton", "photo": "buster_keaton"},
    9012: {"name": "Marion Mack", "photo": "marion_mack"},
    9013: {"name": "Glen Cavender", "photo": "glen_cavender"},
    9014: {"name": "Jim Farley", "photo": None},
    9021: {"name": "Max Schreck", "photo": "max_schreck"},
    9022: {"name": "Gustav von Wangenheim", "photo": "gustav_von_wangenheim"},
    9023: {"name": "Greta Schroder", "photo": None},
    9024: {"name": "Alexander Granach", "photo": "alexander_granach"},
    9031: {"name": "Duane Jones", "photo": "duane_jones"},
    9032: {"name": "Judith O'Dea", "photo": "judith_odea"},
    9033: {"name": "Karl Hardman", "photo": "karl_hardman"},
    9034: {"name": "Marilyn Eastman", "photo": "marilyn_eastman"},
    9035: {"name": "Keith Wayne", "photo": None},
    9041: {"name": "Halina Reijn", "photo": "sintel"},
    9042: {"name": "Thom Hoffman", "photo": None},
    9051: {"name": "Tygo Gernandt", "photo": "proog"},
    9052: {"name": "Cas Jansen", "photo": "emo"},
    9061: {"name": "Derek de Lint", "photo": None},
    9062: {"name": "Sergio Hasselbaink", "photo": None},
    9063: {"name": "Rogier Schippers", "photo": None},
    9071: {"name": "Pierre Bokma", "photo": None},
    9072: {"name": "Reinout Scholten van Aschat", "photo": None},
    9081: {"name": "Big Buck Bunny", "photo": "bunny"},
    9082: {"name": "Frank", "photo": "frank"},
    9083: {"name": "Rinky", "photo": "rinky"},
    9084: {"name": "Gimera", "photo": "gimera"},
    9091: {"name": "Koro", "photo": "koro"},
    9092: {"name": "Oti", "photo": "oti"},
}

# title key (film or series art key) -> [(person id, character)]
CREDITS: dict[str, list[tuple[int, str]]] = {
    "his_girl_friday": [
        (9001, "Walter Burns"),
        (9002, "Hildy Johnson"),
        (9003, "Bruce Baldwin"),
        (9004, "Sheriff Hartwell"),
    ],
    "the_general": [
        (9011, "Johnnie Gray"),
        (9012, "Annabelle Lee"),
        (9013, "Captain Anderson"),
        (9014, "General Thatcher"),
    ],
    "nosferatu": [
        (9021, "Count Orlok"),
        (9022, "Thomas Hutter"),
        (9023, "Ellen Hutter"),
        (9024, "Knock"),
    ],
    "night_of_the_living_dead": [
        (9031, "Ben"),
        (9032, "Barbra"),
        (9033, "Harry Cooper"),
        (9034, "Helen Cooper"),
        (9035, "Tom"),
    ],
    "sintel": [(9041, "Sintel (voice)"), (9042, "Shaman (voice)")],
    "elephants_dream": [(9051, "Proog (voice)"), (9052, "Emo (voice)")],
    "tears_of_steel": [(9061, "Old Thom"), (9062, "Barley"), (9063, "Captain")],
    "cosmos_laundromat": [(9071, "Victor (voice)"), (9072, "Franck (voice)")],
    "big_buck_bunny": [
        (9081, "Himself"),
        (9082, "Flying squirrel"),
        (9083, "Red squirrel"),
        (9084, "Chinchilla"),
    ],
    "series_caminandes": [(9091, "The llama"), (9092, "The penguin")],
}


def _cast_list(key: str) -> list[dict]:
    return [
        {
            "id": person_id,
            "name": PEOPLE[person_id]["name"],
            "character": character,
            "photo": art("cast", f"{PEOPLE[person_id]['photo']}.jpg")
            if PEOPLE[person_id]["photo"]
            else None,
        }
        for person_id, character in CREDITS.get(key, [])
    ]


def _cast_string(key: str) -> str:
    return ", ".join(PEOPLE[person_id]["name"] for person_id, _ in CREDITS.get(key, []))


_SERIES_KEYS: dict[int, str] = {
    2001: "series_blender_open_movies",
    2002: "series_blender_studio_shorts",
    2004: "series_caminandes",
}


def _art_key(url: str) -> str:
    return url.split("/assets/art/")[1].split("/")[0]


# series id -> film keys it includes as episodes
_SERIES_FILMS: dict[int, set[str]] = {
    series_id: {
        _art_key(episode["info"]["movie_image"])
        for episodes in detail["episodes"].values()
        for episode in episodes
    }
    & set(FILMS)
    for series_id, detail in SERIES_INFO.items()
}


def _related_movie(key: str) -> dict:
    vod = VOD_BY_ID[_FILM_IDS[key]]
    return {
        "type": "movie",
        "id": int(vod["stream_id"]),
        "name": vod["name"],
        "cover": vod["stream_icon"],
    }


def _related_series(series_id: int) -> dict:
    series = SERIES_BY_ID[series_id]
    return {
        "type": "series",
        "id": series_id,
        "name": series["name"],
        "cover": series["cover"],
    }


def _film_related(key: str, limit: int = 10) -> list[dict]:
    """Series that include the film, then films sharing the most categories (closest year first)."""
    film = FILMS[key]
    categories = set(film["categories"])
    year = release_year(film["released"])
    others = [
        other
        for other in FILMS
        if other != key and categories & set(FILMS[other]["categories"])
    ]
    others.sort(
        key=lambda other: (
            -len(categories & set(FILMS[other]["categories"])),
            abs(release_year(FILMS[other]["released"]) - year),
        )
    )
    series = [
        _related_series(sid) for sid, films in _SERIES_FILMS.items() if key in films
    ]
    return (series + [_related_movie(other) for other in others])[:limit]


def _series_related(series_id: int, limit: int = 10) -> list[dict]:
    """The other series, then films from this series' genre that it doesn't already include."""
    genre_films = [
        key
        for key in _ORDER
        if key not in _SERIES_FILMS[series_id] and 11 in FILMS[key]["categories"]
    ]
    series = [
        _related_series(sid)
        for sid in (s["series_id"] for s in SERIES)
        if sid != series_id
    ]
    return (series + [_related_movie(key) for key in genre_films])[:limit]


for _key, _stream_id in _FILM_IDS.items():
    VOD_INFO[_stream_id]["cast_list"] = _cast_list(_key)
    VOD_INFO[_stream_id]["related"] = _film_related(_key)
    if CREDITS.get(_key):
        VOD_INFO[_stream_id]["cast"] = VOD_INFO[_stream_id]["actors"] = _cast_string(
            _key
        )

# Collection series credit the casts of the films they include.
for _series_id, _films in _SERIES_FILMS.items():
    _key = _SERIES_KEYS[_series_id]
    if _key not in CREDITS and _films:
        _seen: set[int] = set()
        _collected = [
            (pid, role)
            for film in _ORDER
            if film in _films
            for pid, role in CREDITS.get(film, [])
            if not (pid in _seen or _seen.add(pid))
        ]
        # Pictured members lead the row.
        CREDITS[_key] = sorted(
            _collected, key=lambda credit: PEOPLE[credit[0]]["photo"] is None
        )

for _series in SERIES:
    _key = _SERIES_KEYS[_series["series_id"]]
    _series["cast_list"] = _cast_list(_key)
    _series["related"] = _series_related(_series["series_id"])
    _series["cast"] = _cast_string(_key)


def actor_filmography(person_id: int | None, name: str | None) -> dict | None:
    """m3u-editor's get_actor_filmography shape, limited to this library."""
    if person_id not in PEOPLE and name:
        person_id = next(
            (
                pid
                for pid, person in PEOPLE.items()
                if person["name"].lower() == name.strip().lower()
            ),
            None,
        )
    person = PEOPLE.get(person_id)
    if person is None:
        return None
    credits = []
    for key, roles in CREDITS.items():
        character = next((role for pid, role in roles if pid == person_id), None)
        if character is None:
            continue
        if key in _FILM_IDS:
            vod = VOD_BY_ID[_FILM_IDS[key]]
            credits.append(
                {
                    "tmdb_id": int(vod["stream_id"]),
                    "title": vod["name"],
                    "media_type": "movie",
                    "character": character,
                    "year": vod["year"],
                    "poster_url": vod["stream_icon"],
                    "in_library": True,
                    "local_id": int(vod["stream_id"]),
                }
            )
        else:
            series_id = next(sid for sid, skey in _SERIES_KEYS.items() if skey == key)
            series = SERIES_BY_ID[series_id]
            credits.append(
                {
                    "tmdb_id": series_id,
                    "title": series["name"],
                    "media_type": "tv",
                    "character": character,
                    "year": series["releaseDate"][:4],
                    "poster_url": series["cover"],
                    "in_library": True,
                    "local_id": series_id,
                }
            )
    return {
        "person": {
            "name": person["name"],
            "photo": art("cast", f"{person['photo']}.jpg") if person["photo"] else None,
        },
        "credits": credits,
    }
