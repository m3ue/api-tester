"""
Static mock data for all Xtream API endpoints.

Media sources
-------------
* All streams -> Apple / Mux HLS test streams (confirmed working 2026-07)
* VOD/series artwork -> real Blender Foundation open-movie posters and stills,
  hotlinked from Wikimedia Commons (all CC BY licensed). Solid-color
  placehold.co placeholders were reading as "broken content" to Play Store /
  App Store reviewers, so every movie/series poster now points at real,
  stable, freely-licensed artwork instead.
* Live channel icons -> placehold.co (these aren't tied to real titles, so a
  generated color tile is fine there).

Google Storage gtv-videos-bucket returned 403 as of 2026-07 and has been removed.
Archive.org CDN nodes are intermittently returning 500. HLS-only approach is more
reliable - modern players (ExoPlayer, AVPlayer) follow the redirect transparently.
"""

from __future__ import annotations

from app.config import BASE_URL

# ---------------------------------------------------------------------------
# HLS stream pool (all confirmed 200 OK)
# ---------------------------------------------------------------------------

# Five distinct HLS test streams (all confirmed 200 OK)
_HLS_APPLE_FHLS = (
    "https://devstreaming-cdn.apple.com/videos/streaming/examples/"
    "img_bipbop_adv_example_fmp4/master.m3u8"
)
_HLS_MUX_PTS = "https://test-streams.mux.dev/pts_shift/master.m3u8"
_HLS_MUX_BBB = "https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8"
_HLS_THEO_BBB = "https://cdn.theoplayer.com/video/big_buck_bunny/big_buck_bunny.m3u8"
_HLS_THEO_ED = "https://cdn.theoplayer.com/video/elephants-dream/playlist.m3u8"

# Pool used for live channels only (VOD/series now point at matching content -
# see _SOURCES below. download.blender.org, formerly used for the Big Buck
# Bunny MP4, is now sitting behind a Cloudflare JS challenge that a player's
# plain HTTP GET can't pass, so that source is gone; THEOplayer's HLS copy
# below is used instead).
_HLS_POOL = [
    _HLS_APPLE_FHLS,
    _HLS_MUX_PTS,
    _HLS_MUX_BBB,
    _HLS_THEO_BBB,
    _HLS_THEO_ED,
]

LIVE_HLS_URL = _HLS_APPLE_FHLS
LIVE_HLS_ALT_URL = _HLS_MUX_PTS


def _hls(index: int) -> str:
    return _HLS_POOL[index % len(_HLS_POOL)]


# ---------------------------------------------------------------------------
# Artwork helpers (placehold.co — always-up, real JPEG, no auth)
# Format: https://placehold.co/{w}x{h}/{bg}/{fg}.jpg
# ---------------------------------------------------------------------------


def _poster(bg: str, fg: str = "ffffff") -> str:
    """300×450 movie poster placeholder."""
    return f"https://placehold.co/300x450/{bg}/{fg}.jpg"


def _thumb(bg: str, fg: str = "ffffff") -> str:
    """400×225 channel logo / thumbnail placeholder."""
    return f"https://placehold.co/400x225/{bg}/{fg}.jpg"


def _backdrop(bg: str, fg: str = "ffffff") -> str:
    """1280×720 backdrop image placeholder."""
    return f"https://placehold.co/1280x720/{bg}/{fg}.jpg"


def _channel_icon(stream_id: str) -> str:
    """Self-hosted, procedurally generated channel logo (see app/icons.py)."""
    return f"{BASE_URL}/assets/channel-icon/{stream_id}.png"


# ---------------------------------------------------------------------------
# Real artwork - Blender Foundation open movies (all CC BY 3.0/4.0)
# Hotlinked via Wikimedia Commons' thumbnail renderer, which resizes on the
# fly and is served off Wikimedia's CDN, so it's reliable to hotlink at any
# width without hosting anything ourselves.
# ---------------------------------------------------------------------------


def _wiki(hash_path: str, filename: str, width: int) -> str:
    return (
        f"https://upload.wikimedia.org/wikipedia/commons/thumb/"
        f"{hash_path}/{filename}/{width}px-{filename}"
    )


# poster/backdrop source files per film, as (commons hash-path, filename)
_ART: dict[str, dict[str, tuple[str, str]]] = {
    "big_buck_bunny": {
        "poster": ("c/c5", "Big_buck_bunny_poster_big.jpg"),
        "backdrop": ("7/70", "Big.Buck.Bunny.-.Opening.Screen.png"),
    },
    "elephants_dream": {
        "poster": ("6/6a", "Elephants_Dream_-_Final_Poster_Source.png"),
        "backdrop": ("5/56", "Elephants_Dream_s8_emocu.jpg"),
    },
    "sintel": {
        "poster": ("8/8f", "Sintel_poster.jpg"),
        "backdrop": ("b/b6", "Sintel-screenshot-4.jpg"),
    },
    "tears_of_steel": {
        "poster": ("7/70", "Tos-poster.png"),
        "backdrop": ("4/4b", "Tears_of_Steel_frame_08_4a.jpg"),
    },
    "cosmos_laundromat": {
        "poster": ("e/e9", "Cosmos_Laundromat_Victor_Poster.jpg"),
        "backdrop": ("e/e9", "Cosmos_Laundromat_Victor_Poster.jpg"),
    },
    "spring": {
        "poster": ("0/05", "Spring2019PillarPosterBlender.jpg"),
        "backdrop": ("0/05", "Spring2019PillarPosterBlender.jpg"),
    },
    "sprite_fright": {
        "poster": ("9/98", "Sprite_Fright-movie_poster.png"),
        "backdrop": ("9/98", "Sprite_Fright-movie_poster.png"),
    },
    "coffee_run": {
        "poster": ("a/a7", "Coffee_Run-movie_poster.png"),
        "backdrop": ("a/a7", "Coffee_Run-movie_poster.png"),
    },
}


def _art_poster(key: str, width: int = 500) -> str:
    h, f = _ART[key]["poster"]
    return _wiki(h, f, width)


def _art_backdrop(key: str, width: int = 1280) -> str:
    h, f = _ART[key]["backdrop"]
    return _wiki(h, f, width)


# ---------------------------------------------------------------------------
# Real playback sources - each Blender film's own video, not a generic test
# stream, so what plays actually matches the title/poster/plot shown.
# Big Buck Bunny and Elephants Dream have official HLS copies on THEOplayer's
# CDN (already confirmed reliable elsewhere in this file). The rest are
# served as direct MP4 from Internet Archive, which supports HTTP range
# requests (needed for seeking) and, unlike download.blender.org, isn't
# behind a Cloudflare bot challenge that would block a player's plain GET.
# ---------------------------------------------------------------------------

_SOURCES: dict[str, str] = {
    "big_buck_bunny": _HLS_THEO_BBB,
    "elephants_dream": _HLS_THEO_ED,
    "sintel": "https://archive.org/download/Sintel/sintel-2048-stereo_512kb.mp4",
    "tears_of_steel": "https://archive.org/download/Tears-of-Steel/tears_of_steel_1080p.mp4",
    "cosmos_laundromat": (
        "https://archive.org/download/CosmosLaundromatFirstCycle/"
        "Cosmos%20Laundromat%20-%20First%20Cycle%20%281080p%29.mp4"
    ),
    "spring": (
        "https://archive.org/download/spring_blenderopenmovie/"
        "Spring%20-%20Blender%20Open%20Movie%20-%20YouTube.mp4"
    ),
    "sprite_fright": (
        "https://archive.org/download/sprite-fright/"
        "Sprite%20Fright%20-%20Open%20Movie%20by%20Blender%20Studio-804p.mp4"
    ),
    "coffee_run": "https://archive.org/download/coffee_202209/coffee.mp4",
}

# file extension implied by each source, for container_extension / the M3U
# playlist's stream URL (the redirect itself ignores this - it always
# forwards to the real direct_source regardless of extension)
_SOURCE_EXT: dict[str, str] = {
    "big_buck_bunny": "m3u8",
    "elephants_dream": "m3u8",
    "sintel": "mp4",
    "tears_of_steel": "mp4",
    "cosmos_laundromat": "mp4",
    "spring": "mp4",
    "sprite_fright": "mp4",
    "coffee_run": "mp4",
}


def _source(key: str) -> str:
    return _SOURCES[key]


# VOD stream source: all redirected to cycling HLS streams
VOD_SOURCES: dict[int, str] = {n: _hls(n) for n in range(1001, 1012)}


def episode_source(episode_id: int) -> str:
    return _hls(episode_id)


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

LIVE_CATEGORIES: list[dict] = [
    {"category_id": "1", "category_name": "News", "parent_id": 0},
    {"category_id": "2", "category_name": "Sports", "parent_id": 0},
    {"category_id": "3", "category_name": "Entertainment", "parent_id": 0},
    {"category_id": "4", "category_name": "Kids", "parent_id": 0},
    {"category_id": "5", "category_name": "Documentary", "parent_id": 0},
]

VOD_CATEGORIES: list[dict] = [
    {"category_id": "10", "category_name": "Action", "parent_id": 0},
    {"category_id": "11", "category_name": "Animation", "parent_id": 0},
    {"category_id": "12", "category_name": "Short Films", "parent_id": 0},
    {"category_id": "13", "category_name": "Sci-Fi", "parent_id": 0},
]

SERIES_CATEGORIES: list[dict] = [
    {"category_id": "20", "category_name": "Drama", "parent_id": 0},
    {"category_id": "21", "category_name": "Comedy", "parent_id": 0},
    {"category_id": "22", "category_name": "Animation", "parent_id": 0},
]


# ---------------------------------------------------------------------------
# Live streams
# ---------------------------------------------------------------------------

LIVE_STREAMS: list[dict] = [
    # ── News ──────────────────────────────────────────────────────────────
    {
        "num": 1,
        "name": "Demo News 24",
        "stream_type": "live",
        "stream_id": "101",
        "stream_icon": _channel_icon("101"),
        "epg_channel_id": "demo.news.24",
        "added": "1700000000",
        "category_id": "1",
        "category_ids": [1],
        "tv_archive": 0,
        "tv_archive_duration": 0,
        "custom_sid": "demo-news-24",
        "thumbnail": _channel_icon("101"),
        "direct_source": _hls(1),
    },
    {
        "num": 2,
        "name": "World Report",
        "stream_type": "live",
        "stream_id": "102",
        "stream_icon": _channel_icon("102"),
        "epg_channel_id": "demo.world.report",
        "added": "1700000000",
        "category_id": "1",
        "category_ids": [1],
        "tv_archive": 0,
        "tv_archive_duration": 0,
        "custom_sid": "world-report",
        "thumbnail": _channel_icon("102"),
        "direct_source": _hls(2),
    },
    {
        "num": 3,
        "name": "Business Today",
        "stream_type": "live",
        "stream_id": "103",
        "stream_icon": _channel_icon("103"),
        "epg_channel_id": "demo.business.today",
        "added": "1700000000",
        "category_id": "1",
        "category_ids": [1],
        "tv_archive": 0,
        "tv_archive_duration": 0,
        "custom_sid": "business-today",
        "thumbnail": _channel_icon("103"),
        "direct_source": _hls(0),
    },
    # ── Sports ────────────────────────────────────────────────────────────
    {
        "num": 4,
        "name": "Demo Sports HD",
        "stream_type": "live",
        "stream_id": "201",
        "stream_icon": _channel_icon("201"),
        "epg_channel_id": "demo.sports.hd",
        "added": "1700000000",
        "category_id": "2",
        "category_ids": [2],
        "tv_archive": 0,
        "tv_archive_duration": 0,
        "custom_sid": "demo-sports-hd",
        "thumbnail": _channel_icon("201"),
        "direct_source": _hls(1),
    },
    {
        "num": 5,
        "name": "Sports Extra",
        "stream_type": "live",
        "stream_id": "202",
        "stream_icon": _channel_icon("202"),
        "epg_channel_id": "demo.sports.extra",
        "added": "1700000000",
        "category_id": "2",
        "category_ids": [2],
        "tv_archive": 0,
        "tv_archive_duration": 0,
        "custom_sid": "sports-extra",
        "thumbnail": _channel_icon("202"),
        "direct_source": _hls(2),
    },
    # ── Entertainment ─────────────────────────────────────────────────────
    {
        "num": 6,
        "name": "Demo Entertainment 1",
        "stream_type": "live",
        "stream_id": "301",
        "stream_icon": _channel_icon("301"),
        "epg_channel_id": "demo.entertainment.1",
        "added": "1700000000",
        "category_id": "3",
        "category_ids": [3],
        "tv_archive": 0,
        "tv_archive_duration": 0,
        "custom_sid": "demo-entertainment-1",
        "thumbnail": _channel_icon("301"),
        "direct_source": _hls(0),
    },
    {
        "num": 7,
        "name": "Demo Entertainment 2",
        "stream_type": "live",
        "stream_id": "302",
        "stream_icon": _channel_icon("302"),
        "epg_channel_id": "demo.entertainment.2",
        "added": "1700000000",
        "category_id": "3",
        "category_ids": [3],
        "tv_archive": 0,
        "tv_archive_duration": 0,
        "custom_sid": "demo-entertainment-2",
        "thumbnail": _channel_icon("302"),
        "direct_source": _hls(1),
    },
    {
        "num": 8,
        "name": "Movies & More",
        "stream_type": "live",
        "stream_id": "303",
        "stream_icon": _channel_icon("303"),
        "epg_channel_id": "demo.movies.more",
        "added": "1700000000",
        "category_id": "3",
        "category_ids": [3],
        "tv_archive": 0,
        "tv_archive_duration": 0,
        "custom_sid": "movies-and-more",
        "thumbnail": _channel_icon("303"),
        "direct_source": _hls(2),
    },
    # ── Kids ──────────────────────────────────────────────────────────────
    {
        "num": 9,
        "name": "Kids Zone",
        "stream_type": "live",
        "stream_id": "401",
        "stream_icon": _channel_icon("401"),
        "epg_channel_id": "demo.kids.zone",
        "added": "1700000000",
        "category_id": "4",
        "category_ids": [4],
        "tv_archive": 0,
        "tv_archive_duration": 0,
        "custom_sid": "kids-zone",
        "thumbnail": _channel_icon("401"),
        "direct_source": _hls(0),
    },
    # ── Documentary ───────────────────────────────────────────────────────
    {
        "num": 10,
        "name": "Nature & Science",
        "stream_type": "live",
        "stream_id": "501",
        "stream_icon": _channel_icon("501"),
        "epg_channel_id": "demo.nature.science",
        "added": "1700000000",
        "category_id": "5",
        "category_ids": [5],
        "tv_archive": 0,
        "tv_archive_duration": 0,
        "custom_sid": "nature-science",
        "thumbnail": _channel_icon("501"),
        "direct_source": _hls(1),
    },
]

LIVE_STREAMS_BY_ID: dict[str, dict] = {s["stream_id"]: s for s in LIVE_STREAMS}


# ---------------------------------------------------------------------------
# VOD streams
# ---------------------------------------------------------------------------

VOD_STREAMS: list[dict] = [
    {
        "num": 1,
        "name": "Big Buck Bunny",
        "title": "Big Buck Bunny",
        "year": "2008",
        "stream_type": "movie",
        "stream_id": "1001",
        "stream_icon": _art_poster("big_buck_bunny"),
        "rating": "7.1",
        "rating_5based": 3.55,
        "added": "1700000000",
        "category_id": "11",
        "category_ids": [11],
        "tmdb": "10378",
        "tmdb_id": 10378,
        "container_extension": _SOURCE_EXT["big_buck_bunny"],
        "custom_sid": "big-buck-bunny",
        "direct_source": _source("big_buck_bunny"),
    },
    {
        "num": 2,
        "name": "Elephants Dream",
        "title": "Elephants Dream",
        "year": "2006",
        "stream_type": "movie",
        "stream_id": "1002",
        "stream_icon": _art_poster("elephants_dream"),
        "rating": "6.4",
        "rating_5based": 3.2,
        "added": "1700000000",
        "category_id": "11",
        "category_ids": [11],
        "tmdb": "68051",
        "tmdb_id": 68051,
        "container_extension": _SOURCE_EXT["elephants_dream"],
        "custom_sid": "elephants-dream",
        "direct_source": _source("elephants_dream"),
    },
    {
        "num": 3,
        "name": "Tears of Steel",
        "title": "Tears of Steel",
        "year": "2012",
        "stream_type": "movie",
        "stream_id": "1003",
        "stream_icon": _art_poster("tears_of_steel"),
        "rating": "6.8",
        "rating_5based": 3.4,
        "added": "1700000000",
        "category_id": "13",
        "category_ids": [13],
        "tmdb": "152022",
        "tmdb_id": 152022,
        "container_extension": _SOURCE_EXT["tears_of_steel"],
        "custom_sid": "tears-of-steel",
        "direct_source": _source("tears_of_steel"),
    },
    {
        "num": 4,
        "name": "Sintel",
        "title": "Sintel",
        "year": "2010",
        "stream_type": "movie",
        "stream_id": "1004",
        "stream_icon": _art_poster("sintel"),
        "rating": "7.5",
        "rating_5based": 3.75,
        "added": "1700000000",
        "category_id": "11",
        "category_ids": [11],
        "tmdb": "45745",
        "tmdb_id": 45745,
        "container_extension": _SOURCE_EXT["sintel"],
        "custom_sid": "sintel",
        "direct_source": _source("sintel"),
    },
    {
        "num": 5,
        "name": "Spring",
        "title": "Spring",
        "year": "2019",
        "stream_type": "movie",
        "stream_id": "1006",
        "stream_icon": _art_poster("spring"),
        "rating": "7.6",
        "rating_5based": 3.8,
        "added": "1700000000",
        "category_id": "11",
        "category_ids": [11],
        "tmdb": "0",
        "tmdb_id": 0,
        "container_extension": _SOURCE_EXT["spring"],
        "custom_sid": "spring",
        "direct_source": _source("spring"),
    },
    {
        "num": 6,
        "name": "Sprite Fright",
        "title": "Sprite Fright",
        "year": "2021",
        "stream_type": "movie",
        "stream_id": "1007",
        "stream_icon": _art_poster("sprite_fright"),
        "rating": "7.3",
        "rating_5based": 3.65,
        "added": "1700000000",
        "category_id": "11",
        "category_ids": [11],
        "tmdb": "0",
        "tmdb_id": 0,
        "container_extension": _SOURCE_EXT["sprite_fright"],
        "custom_sid": "sprite-fright",
        "direct_source": _source("sprite_fright"),
    },
    {
        "num": 7,
        "name": "Coffee Run",
        "title": "Coffee Run",
        "year": "2020",
        "stream_type": "movie",
        "stream_id": "1008",
        "stream_icon": _art_poster("coffee_run"),
        "rating": "7.0",
        "rating_5based": 3.5,
        "added": "1700000000",
        "category_id": "12",
        "category_ids": [12],
        "tmdb": "0",
        "tmdb_id": 0,
        "container_extension": _SOURCE_EXT["coffee_run"],
        "custom_sid": "coffee-run",
        "direct_source": _source("coffee_run"),
    },
    {
        "num": 8,
        "name": "Cosmos Laundromat",
        "title": "Cosmos Laundromat",
        "year": "2015",
        "stream_type": "movie",
        "stream_id": "1005",
        "stream_icon": _art_poster("cosmos_laundromat"),
        "rating": "6.9",
        "rating_5based": 3.45,
        "added": "1700000000",
        "category_id": "12",
        "category_ids": [12],
        "tmdb": "0",
        "tmdb_id": 0,
        "container_extension": _SOURCE_EXT["cosmos_laundromat"],
        "custom_sid": "cosmos-laundromat",
        "direct_source": _source("cosmos_laundromat"),
    },
]

VOD_BY_ID: dict[str, dict] = {v["stream_id"]: v for v in VOD_STREAMS}

VOD_INFO: dict[str, dict] = {
    "1001": {
        "tmdb_id": 10378,
        "name": "Big Buck Bunny",
        "o_name": "Big Buck Bunny",
        "cover_big": _art_poster("big_buck_bunny"),
        "movie_image": _art_poster("big_buck_bunny"),
        "release_date": "2008-04-10",
        "episode_run_time": 10,
        "youtube_trailer": "aqz-KE-bpKQ",
        "director": "Sacha Goedegebure",
        "actors": "No voice actors",
        "cast": "No voice actors",
        "description": "A large and lovable rabbit deals with three tiny bullies led by a flying squirrel.",
        "plot": "A large and lovable rabbit deals with three tiny bullies led by a flying squirrel.",
        "age": "G",
        "mpaa_rating": "G",
        "rating_count_kinopoisk": 0,
        "country": "Netherlands",
        "genre": "Animation, Short, Comedy",
        "backdrop_path": [_art_backdrop("big_buck_bunny")],
        "duration_secs": 596,
        "duration": "00:09:56",
        "bitrate": 0,
        "rating": "7.1",
        "releasedate": "2008-04-10",
        "subtitles": [],
        "kinopoisk_url": "",
    },
    "1002": {
        "tmdb_id": 68051,
        "name": "Elephants Dream",
        "o_name": "Elephants Dream",
        "cover_big": _art_poster("elephants_dream"),
        "movie_image": _art_poster("elephants_dream"),
        "release_date": "2006-03-24",
        "episode_run_time": 11,
        "youtube_trailer": "",
        "director": "Bassam Kurdali",
        "actors": "Cas Jansen, Tygo Gernandt",
        "cast": "Cas Jansen, Tygo Gernandt",
        "description": "Two strange characters explore a capricious and seemingly infinite machine.",
        "plot": "Two strange characters explore a capricious and seemingly infinite machine.",
        "age": "",
        "mpaa_rating": "",
        "rating_count_kinopoisk": 0,
        "country": "Netherlands",
        "genre": "Animation, Short, Sci-Fi",
        "backdrop_path": [_art_backdrop("elephants_dream")],
        "duration_secs": 654,
        "duration": "00:10:54",
        "bitrate": 0,
        "rating": "6.4",
        "releasedate": "2006-03-24",
        "subtitles": [],
        "kinopoisk_url": "",
    },
    "1003": {
        "tmdb_id": 152022,
        "name": "Tears of Steel",
        "o_name": "Tears of Steel",
        "cover_big": _art_poster("tears_of_steel"),
        "movie_image": _art_poster("tears_of_steel"),
        "release_date": "2012-09-26",
        "episode_run_time": 12,
        "youtube_trailer": "R6MlUcmOul8",
        "director": "Ian Hubert",
        "actors": "Derek de Lint, Sergio Hasselbaink, Rogier Schippers",
        "cast": "Derek de Lint, Sergio Hasselbaink, Rogier Schippers",
        "description": "In a post-apocalyptic future, a group of warriors and scientists takes refuge in Amsterdam.",
        "plot": "In a post-apocalyptic future, a group of warriors and scientists takes refuge in Amsterdam.",
        "age": "PG",
        "mpaa_rating": "PG",
        "rating_count_kinopoisk": 0,
        "country": "Netherlands",
        "genre": "Short, Sci-Fi, Action",
        "backdrop_path": [_art_backdrop("tears_of_steel")],
        "duration_secs": 734,
        "duration": "00:12:14",
        "bitrate": 0,
        "rating": "6.8",
        "releasedate": "2012-09-26",
        "subtitles": [],
        "kinopoisk_url": "",
    },
    "1004": {
        "tmdb_id": 45745,
        "name": "Sintel",
        "o_name": "Sintel",
        "cover_big": _art_poster("sintel"),
        "movie_image": _art_poster("sintel"),
        "release_date": "2010-09-27",
        "episode_run_time": 14,
        "youtube_trailer": "eRsGyueVLvQ",
        "director": "Colin Levy",
        "actors": "Halina Reijn",
        "cast": "Halina Reijn",
        "description": "A lonely young woman befriends a small dragon. After he is taken from her, she sets out on a quest to find him.",
        "plot": "A lonely young woman befriends a small dragon. After he is taken from her, she sets out on a quest to find him.",
        "age": "PG",
        "mpaa_rating": "PG",
        "rating_count_kinopoisk": 0,
        "country": "Netherlands",
        "genre": "Animation, Short, Fantasy",
        "backdrop_path": [_art_backdrop("sintel")],
        "duration_secs": 888,
        "duration": "00:14:48",
        "bitrate": 0,
        "rating": "7.5",
        "releasedate": "2010-09-27",
        "subtitles": [],
        "kinopoisk_url": "",
    },
    "1006": {
        "tmdb_id": 0,
        "name": "Spring",
        "o_name": "Spring",
        "cover_big": _art_poster("spring"),
        "movie_image": _art_poster("spring"),
        "release_date": "2019-04-04",
        "episode_run_time": 7,
        "youtube_trailer": "WhWc3b3KhnY",
        "director": "Andreas Goralczyk",
        "actors": "No voice actors",
        "cast": "No voice actors",
        "description": "A shepherdess and her dog embark on a journey to discover the mysterious magic behind the end of winter.",
        "plot": "A shepherdess and her dog embark on a journey to discover the mysterious magic behind the end of winter.",
        "age": "G",
        "mpaa_rating": "G",
        "rating_count_kinopoisk": 0,
        "country": "Netherlands",
        "genre": "Animation, Short, Fantasy",
        "backdrop_path": [_art_backdrop("spring")],
        "duration_secs": 420,
        "duration": "00:07:00",
        "bitrate": 0,
        "rating": "7.6",
        "releasedate": "2019-04-04",
        "subtitles": [],
        "kinopoisk_url": "",
    },
    "1007": {
        "tmdb_id": 0,
        "name": "Sprite Fright",
        "o_name": "Sprite Fright",
        "cover_big": _art_poster("sprite_fright"),
        "movie_image": _art_poster("sprite_fright"),
        "release_date": "2021-09-22",
        "episode_run_time": 9,
        "youtube_trailer": "",
        "director": "Matthew Luhn",
        "actors": "No voice actors",
        "cast": "No voice actors",
        "description": "A group of teens on a camping trip must survive the night after waking a sprite from an ancient tree.",
        "plot": "A group of teens on a camping trip must survive the night after waking a sprite from an ancient tree.",
        "age": "PG",
        "mpaa_rating": "PG",
        "rating_count_kinopoisk": 0,
        "country": "Netherlands",
        "genre": "Animation, Short, Horror, Comedy",
        "backdrop_path": [_art_backdrop("sprite_fright")],
        "duration_secs": 540,
        "duration": "00:09:00",
        "bitrate": 0,
        "rating": "7.3",
        "releasedate": "2021-09-22",
        "subtitles": [],
        "kinopoisk_url": "",
    },
    "1008": {
        "tmdb_id": 0,
        "name": "Coffee Run",
        "o_name": "Coffee Run",
        "cover_big": _art_poster("coffee_run"),
        "movie_image": _art_poster("coffee_run"),
        "release_date": "2020-12-15",
        "episode_run_time": 3,
        "youtube_trailer": "",
        "director": "Hjalti Hjalmarsson",
        "actors": "No voice actors",
        "cast": "No voice actors",
        "description": "A robot on a coffee run through the woods discovers she is being pursued.",
        "plot": "A robot on a coffee run through the woods discovers she is being pursued.",
        "age": "G",
        "mpaa_rating": "G",
        "rating_count_kinopoisk": 0,
        "country": "Netherlands",
        "genre": "Animation, Short, Sci-Fi",
        "backdrop_path": [_art_backdrop("coffee_run")],
        "duration_secs": 195,
        "duration": "00:03:15",
        "bitrate": 0,
        "rating": "7.0",
        "releasedate": "2020-12-15",
        "subtitles": [],
        "kinopoisk_url": "",
    },
    "1005": {
        "tmdb_id": 0,
        "name": "Cosmos Laundromat",
        "o_name": "Cosmos Laundromat - First Cycle",
        "cover_big": _art_poster("cosmos_laundromat"),
        "movie_image": _art_poster("cosmos_laundromat"),
        "release_date": "2015-09-18",
        "episode_run_time": 12,
        "youtube_trailer": "-c5UARdIJnI",
        "director": "Mathieu Auvray",
        "actors": "No voice actors",
        "cast": "No voice actors",
        "description": "A suicidal sheep gets a second chance at life care of a mysterious stranger with a butterfly net.",
        "plot": "A suicidal sheep gets a second chance at life care of a mysterious stranger with a butterfly net.",
        "age": "PG",
        "mpaa_rating": "PG",
        "rating_count_kinopoisk": 0,
        "country": "Netherlands",
        "genre": "Animation, Short, Comedy",
        "backdrop_path": [_art_backdrop("cosmos_laundromat")],
        "duration_secs": 720,
        "duration": "00:12:00",
        "bitrate": 0,
        "rating": "6.9",
        "releasedate": "2015-09-18",
        "subtitles": [],
        "kinopoisk_url": "",
    },
}


# ---------------------------------------------------------------------------
# Series helper — must be defined before SERIES_INFO
# ---------------------------------------------------------------------------


def _ep(
    ep_id: int,
    ep_num: int,
    season: int,
    title: str,
    plot: str,
    release_date: str,
    duration_secs: int,
    duration: str,
    art_key: str | None = None,
) -> dict:
    thumb = _art_poster(art_key) if art_key else _thumb("263238", "80cbc4")
    source = _source(art_key) if art_key else episode_source(ep_id)
    ext = _SOURCE_EXT[art_key] if art_key else "m3u8"
    return {
        "id": str(ep_id),
        "episode_num": ep_num,
        "title": title,
        "container_extension": ext,
        "info": {
            "release_date": release_date,
            "plot": plot,
            "duration_secs": duration_secs,
            "duration": duration,
            "movie_image": thumb,
            "bitrate": 0,
            "rating": "7.0",
            "season": str(season),
            "tmdb_id": "0",
            "cover_big": thumb,
        },
        "added": "1700000000",
        "season": season,
        "stream_id": str(ep_id),
        "direct_source": source,
    }


# ---------------------------------------------------------------------------
# Series list
# ---------------------------------------------------------------------------

SERIES: list[dict] = [
    {
        "num": 1,
        "name": "Blender Open Movies",
        "series_id": 2001,
        "cover": _art_poster("big_buck_bunny"),
        "plot": "A curated collection of short animated films produced by the Blender Institute using free and open-source software.",
        "cast": "Various",
        "director": "Various",
        "genre": "Animation, Short",
        "releaseDate": "2006-03-24",
        "last_modified": "1700000000",
        "rating": "7.8",
        "rating_5based": 3.9,
        "backdrop_path": [_art_backdrop("big_buck_bunny")],
        "tmdb": "0",
        "tmdb_id": 0,
        "youtube_trailer": "aqz-KE-bpKQ",
        "episode_run_time": "11",
        "category_id": "22",
    },
    {
        "num": 2,
        "name": "Demo Drama Series",
        "series_id": 2002,
        "cover": _art_poster("tears_of_steel"),
        "plot": "A fictional drama series for testing IPTV applications. All episodes stream successfully.",
        "cast": "Test Actor A, Test Actor B, Jane Demo",
        "director": "Demo Director",
        "genre": "Drama",
        "releaseDate": "2020-01-15",
        "last_modified": "1700000000",
        "rating": "7.2",
        "rating_5based": 3.6,
        "backdrop_path": [_art_backdrop("tears_of_steel")],
        "tmdb": "0",
        "tmdb_id": 0,
        "youtube_trailer": "",
        "episode_run_time": "45",
        "category_id": "20",
    },
    {
        "num": 3,
        "name": "Demo Comedy Show",
        "series_id": 2003,
        "cover": _art_poster("cosmos_laundromat"),
        "plot": "A light-hearted comedy show for testing series playback, season browsing, and episode navigation.",
        "cast": "Funny Person 1, Funny Person 2, Comedian Three",
        "director": "Comedy Director",
        "genre": "Comedy",
        "releaseDate": "2021-03-01",
        "last_modified": "1700000000",
        "rating": "6.8",
        "rating_5based": 3.4,
        "backdrop_path": [_art_backdrop("cosmos_laundromat")],
        "tmdb": "0",
        "tmdb_id": 0,
        "youtube_trailer": "",
        "episode_run_time": "22",
        "category_id": "21",
    },
]

SERIES_BY_ID: dict[int, dict] = {s["series_id"]: s for s in SERIES}


# ---------------------------------------------------------------------------
# Series detailed info (seasons + episodes)
# ---------------------------------------------------------------------------


def _season(
    num: int,
    name: str,
    ep_count: int,
    overview: str,
    air_date: str,
    duration: str,
    art_key: str | None = None,
) -> dict:
    cover = _art_poster(art_key) if art_key else _poster("263238", "80cbc4")
    backdrop = _art_backdrop(art_key) if art_key else _backdrop("263238", "80cbc4")
    return {
        "name": name,
        "episode_count": ep_count,
        "overview": overview,
        "air_date": air_date,
        "cover": cover,
        "cover_tmdb": None,
        "season_number": num,
        "cover_big": backdrop,
        "releaseDate": air_date,
        "duration": duration,
    }


SERIES_INFO: dict[int, dict] = {
    2001: {
        "seasons": [
            _season(
                1,
                "Season 1 - Early Films",
                3,
                "The first batch of Blender open movies.",
                "2006-03-24",
                "33",
                art_key="elephants_dream",
            ),
            _season(
                2,
                "Season 2 - 2010s Films",
                3,
                "Blender open movies from the 2010s.",
                "2010-09-27",
                "39",
                art_key="sintel",
            ),
        ],
        "episodes": {
            1: [
                _ep(
                    3001,
                    1,
                    1,
                    "Elephants Dream",
                    "Two characters explore a vast infinite machine.",
                    "2006-03-24",
                    654,
                    "00:10:54",
                    art_key="elephants_dream",
                ),
                _ep(
                    3002,
                    2,
                    1,
                    "Big Buck Bunny",
                    "A lovable giant rabbit fends off three tiny bullies.",
                    "2008-04-10",
                    596,
                    "00:09:56",
                    art_key="big_buck_bunny",
                ),
                _ep(
                    3003,
                    3,
                    1,
                    "Coffee Run",
                    "A robot on a coffee run through the woods discovers she is being pursued.",
                    "2020-12-15",
                    195,
                    "00:03:15",
                    art_key="coffee_run",
                ),
            ],
            2: [
                _ep(
                    3004,
                    1,
                    2,
                    "Sintel",
                    "A young woman embarks on a quest to find her dragon.",
                    "2010-09-27",
                    888,
                    "00:14:48",
                    art_key="sintel",
                ),
                _ep(
                    3005,
                    2,
                    2,
                    "Tears of Steel",
                    "Warriors seek refuge in post-apocalyptic Amsterdam.",
                    "2012-09-26",
                    734,
                    "00:12:14",
                    art_key="tears_of_steel",
                ),
                _ep(
                    3006,
                    3,
                    2,
                    "Spring",
                    "A shepherdess and her dog discover the magic behind the end of winter.",
                    "2019-04-04",
                    420,
                    "00:07:00",
                    art_key="spring",
                ),
            ],
        },
    },
    2002: {
        "seasons": [
            _season(
                1,
                "Season 1",
                4,
                "The gripping first season of Demo Drama Series.",
                "2020-01-15",
                "45",
            ),
            _season(
                2,
                "Season 2",
                2,
                "The stakes are higher in Season 2.",
                "2021-01-10",
                "45",
            ),
        ],
        "episodes": {
            1: [
                _ep(
                    4001,
                    1,
                    1,
                    "Pilot",
                    "The story begins when a mysterious stranger arrives in town.",
                    "2020-01-15",
                    2700,
                    "00:45:00",
                ),
                _ep(
                    4002,
                    2,
                    1,
                    "The Next Step",
                    "Old secrets come to light as tensions rise.",
                    "2020-01-22",
                    2700,
                    "00:45:00",
                ),
                _ep(
                    4003,
                    3,
                    1,
                    "Turning Point",
                    "A major revelation changes everything.",
                    "2020-01-29",
                    2700,
                    "00:45:00",
                ),
                _ep(
                    4004,
                    4,
                    1,
                    "Season Finale",
                    "All threads converge in a shocking conclusion.",
                    "2020-02-05",
                    2700,
                    "00:45:00",
                ),
            ],
            2: [
                _ep(
                    4005,
                    1,
                    2,
                    "New Beginnings",
                    "Season 2 opens with an unexpected twist.",
                    "2021-01-10",
                    2700,
                    "00:45:00",
                ),
                _ep(
                    4006,
                    2,
                    2,
                    "The End Game",
                    "The saga reaches its dramatic conclusion.",
                    "2021-01-17",
                    2700,
                    "00:45:00",
                ),
            ],
        },
    },
    2003: {
        "seasons": [
            _season(
                1,
                "Season 1",
                3,
                "Laugh out loud in the debut season.",
                "2021-03-01",
                "22",
            ),
        ],
        "episodes": {
            1: [
                _ep(
                    5001,
                    1,
                    1,
                    "Funny Business",
                    "The gang's latest scheme goes hilariously wrong.",
                    "2021-03-01",
                    1320,
                    "00:22:00",
                ),
                _ep(
                    5002,
                    2,
                    1,
                    "Double Trouble",
                    "Two problems, one terrible solution.",
                    "2021-03-08",
                    1320,
                    "00:22:00",
                ),
                _ep(
                    5003,
                    3,
                    1,
                    "Grand Finale",
                    "Everything comes together in the funniest episode yet.",
                    "2021-03-15",
                    1320,
                    "00:22:00",
                ),
            ],
        },
    },
}

# Flat episode-id → source URL lookup (used by /series/ stream redirect)
EPISODE_SOURCES: dict[str, str] = {}
for _sid, _sinfo in SERIES_INFO.items():
    for _season_eps in _sinfo["episodes"].values():
        for _ep_data in _season_eps:
            EPISODE_SOURCES[_ep_data["stream_id"]] = _ep_data["direct_source"]
