"""
API integration tests using FastAPI's TestClient.
"""

from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, follow_redirects=False)

VALID_USER = "testuser"
VALID_PASS = "testpass"
BASE = f"/player_api.php?username={VALID_USER}&password={VALID_PASS}"


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


def test_missing_credentials_returns_401():
    r = client.get("/player_api.php")
    assert r.status_code == 401


def test_invalid_credentials_returns_401():
    r = client.get("/player_api.php?username=bad&password=wrong")
    assert r.status_code == 401


def test_valid_credentials_return_200():
    r = client.get(BASE)
    assert r.status_code == 200


# ---------------------------------------------------------------------------
# Panel / user info
# ---------------------------------------------------------------------------


def test_panel_action_structure():
    r = client.get(f"{BASE}&action=panel")
    assert r.status_code == 200
    data = r.json()
    assert "user_info" in data
    assert "server_info" in data
    assert data["user_info"]["auth"] == 1
    assert data["user_info"]["status"] == "Active"


def test_get_user_info():
    r = client.get(f"{BASE}&action=get_user_info")
    assert r.status_code == 200
    data = r.json()
    assert data["user_info"]["username"] == VALID_USER


def test_get_account_info():
    r = client.get(f"{BASE}&action=get_account_info")
    assert r.status_code == 200
    assert "user_info" in r.json()


def test_get_server_info():
    r = client.get(f"{BASE}&action=get_server_info")
    assert r.status_code == 200
    assert "server_info" in r.json()


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------


def test_live_categories():
    r = client.get(f"{BASE}&action=get_live_categories")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    assert len(data) > 0
    assert "category_id" in data[0]
    assert "category_name" in data[0]


def test_vod_categories():
    r = client.get(f"{BASE}&action=get_vod_categories")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    assert len(data) > 0


def test_series_categories():
    r = client.get(f"{BASE}&action=get_series_categories")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    assert len(data) > 0


# ---------------------------------------------------------------------------
# Live streams
# ---------------------------------------------------------------------------


def test_get_live_streams():
    r = client.get(f"{BASE}&action=get_live_streams")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    assert len(data) >= 10
    first = data[0]
    assert first["stream_type"] == "live"
    assert "stream_id" in first
    assert "direct_source" in first


def test_live_streams_category_filter():
    r = client.get(f"{BASE}&action=get_live_streams&category_id=1")
    assert r.status_code == 200
    data = r.json()
    assert all(s["category_id"] == "1" for s in data)


def test_live_streams_no_results_for_unknown_category():
    r = client.get(f"{BASE}&action=get_live_streams&category_id=999")
    assert r.status_code == 200
    assert r.json() == []


# ---------------------------------------------------------------------------
# VOD streams
# ---------------------------------------------------------------------------


def test_get_vod_streams():
    r = client.get(f"{BASE}&action=get_vod_streams")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    assert len(data) > 0
    first = data[0]
    assert first["stream_type"] == "movie"
    assert "tmdb_id" in first
    assert "container_extension" in first


def test_get_vod_info():
    r = client.get(f"{BASE}&action=get_vod_info&vod_id=1001")
    assert r.status_code == 200
    data = r.json()
    assert "movie_data" in data
    assert "info" in data
    assert data["info"]["name"] == "Big Buck Bunny"


def test_get_vod_info_missing_id():
    r = client.get(f"{BASE}&action=get_vod_info")
    assert r.status_code == 400


def test_get_vod_info_not_found():
    r = client.get(f"{BASE}&action=get_vod_info&vod_id=9999")
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Series
# ---------------------------------------------------------------------------


def test_get_series():
    r = client.get(f"{BASE}&action=get_series")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    assert len(data) >= 3
    assert "series_id" in data[0]


def test_get_series_info():
    r = client.get(f"{BASE}&action=get_series_info&series_id=2001")
    assert r.status_code == 200
    data = r.json()
    assert "info" in data
    assert "episodes" in data
    assert "seasons" in data
    assert data["info"]["name"] == "Blender Open Movies"


def test_get_series_info_missing_id():
    r = client.get(f"{BASE}&action=get_series_info")
    assert r.status_code == 400


def test_get_series_info_not_found():
    r = client.get(f"{BASE}&action=get_series_info&series_id=9999")
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# EPG
# ---------------------------------------------------------------------------


def test_get_short_epg():
    r = client.get(f"{BASE}&action=get_short_epg&stream_id=101")
    assert r.status_code == 200
    data = r.json()
    assert "epg_listings" in data
    assert len(data["epg_listings"]) == 4  # default limit


def test_get_short_epg_with_limit():
    r = client.get(f"{BASE}&action=get_short_epg&stream_id=101&limit=2")
    assert r.status_code == 200
    data = r.json()
    assert len(data["epg_listings"]) == 2


def test_get_short_epg_missing_stream_id():
    r = client.get(f"{BASE}&action=get_short_epg")
    assert r.status_code == 400


def test_get_simple_data_table():
    r = client.get(f"{BASE}&action=get_simple_data_table&stream_id=101")
    assert r.status_code == 200
    data = r.json()
    assert "epg_listings" in data
    assert len(data["epg_listings"]) > 0
    # Titles should be base64-encoded
    import base64

    first_title_decoded = base64.b64decode(data["epg_listings"][0]["title"]).decode()
    assert len(first_title_decoded) > 0


# ---------------------------------------------------------------------------
# Stream redirects
# ---------------------------------------------------------------------------


def test_live_stream_redirect():
    r = client.get(f"/live/{VALID_USER}/{VALID_PASS}/101.ts")
    assert r.status_code == 302
    assert r.headers["location"].startswith("https://")


def test_vod_stream_redirect():
    r = client.get(f"/movie/{VALID_USER}/{VALID_PASS}/1001.m3u8")
    assert r.status_code == 302
    assert r.headers["location"].startswith("https://")


def test_series_stream_redirect():
    r = client.get(f"/series/{VALID_USER}/{VALID_PASS}/3001.m3u8")
    assert r.status_code == 302
    assert r.headers["location"].startswith("https://")


def test_stream_redirect_unauth():
    r = client.get("/live/bad/creds/101.ts")
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# M3U playlist
# ---------------------------------------------------------------------------


def test_get_m3u_playlist():
    r = client.get(
        f"/get.php?username={VALID_USER}&password={VALID_PASS}&type=m3u_plus"
    )
    assert r.status_code == 200
    assert r.text.startswith("#EXTM3U")
    assert "#EXTINF" in r.text


def test_get_m3u_unauth():
    r = client.get("/get.php?username=bad&password=wrong&type=m3u_plus")
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# Invalid action
# ---------------------------------------------------------------------------


def test_xmltv_serves_the_guide_for_every_live_channel():
    import xml.etree.ElementTree as ElementTree

    r = client.get(f"/xmltv.php?username={VALID_USER}&password={VALID_PASS}")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/xml")
    tv = ElementTree.fromstring(r.content)
    channel_ids = {channel.get("id") for channel in tv.findall("channel")}
    m3u = client.get(f"/get.php?username={VALID_USER}&password={VALID_PASS}").text
    # Every channel the M3U lists has a guide under its tvg-id, so the editor maps them all
    for line in m3u.splitlines():
        if 'tvg-id="demo.' in line:
            assert line.split('tvg-id="')[1].split('"')[0] in channel_ids
    programmes = tv.findall("programme")
    assert programmes
    now = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    for channel_id in channel_ids:
        on_now = [
            p
            for p in programmes
            if p.get("channel") == channel_id
            and p.get("start")[:14] <= now < p.get("stop")[:14]
        ]
        assert len(on_now) == 1, channel_id
    assert tv.find("programme/episode-num[@system='xmltv_ns']") is not None


def test_xmltv_requires_credentials():
    assert client.get("/xmltv.php").status_code == 401
    assert client.get("/xmltv.php?username=bad&password=wrong").status_code == 401


def test_get_epg_batch():
    # Like m3u-editor: a whole day per call, `limit` ignored.
    r = client.get(f"{BASE}&action=get_epg_batch&stream_ids=101,201&limit=2")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, dict)
    assert "101" in data
    assert "201" in data
    assert len(data["101"]) > 2


def test_get_epg_batch_covers_requested_day_without_gaps():
    r = client.get(f"{BASE}&action=get_epg_batch&stream_ids=303&date=2026-10-29")
    listings = r.json()["303"]
    starts = [int(p["start_timestamp"]) for p in listings]
    stops = [int(p["stop_timestamp"]) for p in listings]
    day_start = int(datetime(2026, 10, 29, tzinfo=timezone.utc).timestamp())
    assert starts[0] <= day_start
    assert stops[-1] >= day_start + 86400
    assert all(stops[i] == starts[i + 1] for i in range(len(listings) - 1))


def test_get_epg_batch_details_carry_artwork():
    r = client.get(f"{BASE}&action=get_epg_batch&stream_ids=304&details=1")
    listing = next(p for p in r.json()["304"] if p["title"] != "Silver Screen Stories")
    assert listing["poster_url"].endswith("/poster.jpg")
    assert listing["backdrop_url"].endswith("/backdrop.jpg")
    assert listing["category"] == "Movie"
    assert listing["year"] > 1900


def test_get_epg_batch_without_details_omits_extras():
    r = client.get(f"{BASE}&action=get_epg_batch&stream_ids=304")
    assert all("poster_url" not in p for p in r.json()["304"])


def test_get_epg_batch_invalid_date():
    r = client.get(f"{BASE}&action=get_epg_batch&stream_ids=101&date=yesterday")
    assert r.status_code == 400


def test_get_epg_batch_unknown_ids():
    r = client.get(f"{BASE}&action=get_epg_batch&stream_ids=9999")
    assert r.status_code == 200
    assert r.json() == {}


def test_tv_notifications():
    r = client.get(f"/api/tv/{VALID_USER}/{VALID_PASS}/notifications")
    assert r.status_code == 200
    data = r.json()
    assert "notifications" in data
    assert data["notifications"] == []


def test_tv_notifications_unauth():
    r = client.get("/api/tv/bad/creds/notifications")
    assert r.status_code == 401


def test_invalid_action_returns_400():
    r = client.get(f"{BASE}&action=do_something_invalid")
    assert r.status_code == 400


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


def test_health_endpoint():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_root_endpoint():
    r = client.get("/")
    assert r.status_code == 200


# ---------------------------------------------------------------------------
# Catalog order and artwork
# ---------------------------------------------------------------------------


def test_vod_streams_newest_first():
    data = client.get(f"{BASE}&action=get_vod_streams").json()
    years = [int(v["year"]) for v in data]
    added = [int(v["added"]) for v in data]
    assert years == sorted(years, reverse=True)
    assert added == sorted(added, reverse=True)


def test_series_newest_first():
    data = client.get(f"{BASE}&action=get_series").json()
    modified = [int(s["last_modified"]) for s in data]
    assert modified == sorted(modified, reverse=True)


def test_every_referenced_art_file_exists():
    from app.config import BASE_URL
    from app.data import SERIES, SERIES_INFO, VOD_INFO, VOD_STREAMS

    urls = [v["stream_icon"] for v in VOD_STREAMS]
    for info in VOD_INFO.values():
        urls += [info["cover_big"], info["clearlogo"], *info["backdrop_path"]]
    for series in SERIES:
        urls += [series["cover"], series["clearlogo"], *series["backdrop_path"]]
    for detail in SERIES_INFO.values():
        urls += [
            season[key]
            for season in detail["seasons"]
            for key in ("cover", "cover_big")
        ]
        for episodes in detail["episodes"].values():
            urls += [episode["info"]["movie_image"] for episode in episodes]
    art_root = Path(__file__).resolve().parent.parent / "app" / "static" / "art"
    for url in urls:
        assert url.startswith(f"{BASE_URL}/assets/art/"), url
        assert (art_root / url.removeprefix(f"{BASE_URL}/assets/art/")).is_file(), url


def test_art_is_served_with_cache_headers():
    r = client.get("/assets/art/big_buck_bunny/poster.jpg")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/jpeg"
    assert "max-age" in r.headers["cache-control"]


def _art_size(url: str) -> tuple[int, int]:
    from PIL import Image

    from app.config import BASE_URL

    art_root = Path(__file__).resolve().parent.parent / "app" / "static" / "art"
    with Image.open(art_root / url.removeprefix(f"{BASE_URL}/assets/art/")) as image:
        return image.size


def test_poster_fields_are_portrait_and_backdrops_landscape():
    from app.data import SERIES, SERIES_INFO, VOD_INFO, VOD_STREAMS

    posters = [v["stream_icon"] for v in VOD_STREAMS]
    posters += [info["cover_big"] for info in VOD_INFO.values()]
    posters += [series["cover"] for series in SERIES]
    backdrops = [url for info in VOD_INFO.values() for url in info["backdrop_path"]]
    backdrops += [url for series in SERIES for url in series["backdrop_path"]]
    for detail in SERIES_INFO.values():
        # Clients read the season poster from cover_big first, then cover.
        posters += [
            season[key]
            for season in detail["seasons"]
            for key in ("cover", "cover_big")
        ]
    for url in posters:
        width, height = _art_size(url)
        assert height > width, url
    for url in backdrops:
        width, height = _art_size(url)
        assert width > height, url


def test_clearlogos_are_transparent_and_wide():
    from PIL import Image

    art_root = Path(__file__).resolve().parent.parent / "app" / "static" / "art"
    for logo in art_root.glob("*/logo.png"):
        with Image.open(logo) as image:
            assert image.mode == "RGBA", logo
            assert image.width > image.height, logo
            assert image.getchannel("A").getextrema()[0] == 0, logo


def test_published_tmdb_ids_match_their_titles():
    from app.data import VOD_BY_ID

    expected = {
        "Big Buck Bunny": 10378,
        "Elephants Dream": 9761,
        "Tears of Steel": 133701,
        "Sintel": 45745,
    }
    by_name = {
        vod["name"]: vod["tmdb_id"] for vod in VOD_BY_ID.values() if vod["tmdb_id"]
    }
    assert by_name == expected


def test_vod_info_has_clearlogo():
    data = client.get(f"{BASE}&action=get_vod_info&vod_id=1012").json()
    assert data["info"]["clearlogo"].endswith("/charge/logo.png")


# ---------------------------------------------------------------------------
# Viewers and progress
# ---------------------------------------------------------------------------

DEMO_VIEWER = "01JDEMOVIEWER0000000000ADMN"


def test_get_viewers():
    data = client.get(f"{BASE}&action=get_viewers").json()
    assert data[0]["ulid"] == DEMO_VIEWER
    assert data[0]["is_admin"] is True


def test_recently_watched_is_seeded_and_enriched():
    data = client.get(
        f"{BASE}&action=get_recently_watched&viewer_id={DEMO_VIEWER}&limit=20"
    ).json()
    assert len(data) >= 3
    updated = [entry["updated_at"] for entry in data]
    assert updated == sorted(updated, reverse=True)
    movie = next(entry for entry in data if entry["content_type"] == "vod")
    assert movie["title"] and movie["thumbnail_url"] and movie["backdrop_url"]
    episode = next(entry for entry in data if entry["content_type"] == "episode")
    assert episode["series_id"] and episode["episode_number"]


def test_update_progress_round_trip():
    body = {
        "viewer_id": DEMO_VIEWER,
        "content_type": "vod",
        "stream_id": "1103",
        "position_seconds": "600",
        "duration_seconds": "4724",
        "completed": "false",
    }
    r = client.post(f"{BASE}&action=update_progress", json=body)
    assert r.status_code == 200
    data = client.get(
        f"{BASE}&action=get_progress&viewer_id={DEMO_VIEWER}&content_type=vod&stream_id=1103"
    ).json()
    assert data["position_seconds"] == 600
    recent = client.get(
        f"{BASE}&action=get_recently_watched&viewer_id={DEMO_VIEWER}"
    ).json()
    assert recent[0]["stream_id"] == 1103


def test_completed_progress_leaves_continue_watching():
    body = {
        "viewer_id": DEMO_VIEWER,
        "content_type": "vod",
        "stream_id": "1104",
        "position_seconds": "5500",
        "completed": "true",
    }
    client.post(f"{BASE}&action=update_progress", json=body)
    recent = client.get(
        f"{BASE}&action=get_recently_watched&viewer_id={DEMO_VIEWER}&limit=50"
    ).json()
    assert all(entry["stream_id"] != 1104 for entry in recent)


def test_get_series_progress():
    data = client.get(
        f"{BASE}&action=get_series_progress&viewer_id={DEMO_VIEWER}&series_id=2004"
    ).json()
    assert [entry["stream_id"] for entry in data] == [6002]


def test_progress_unknown_viewer():
    r = client.get(f"{BASE}&action=get_recently_watched&viewer_id=nobody")
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Cast, related and filmography
# ---------------------------------------------------------------------------


def test_vod_info_cast_list_and_related():
    info = client.get(f"{BASE}&action=get_vod_info&vod_id=1102").json()["info"]
    names = [member["name"] for member in info["cast_list"]]
    assert names[:2] == ["Cary Grant", "Rosalind Russell"]
    assert info["cast_list"][0]["character"] == "Walter Burns"
    assert info["cast_list"][0]["photo"].endswith("/cast/cary_grant.jpg")
    assert info["cast"].startswith("Cary Grant")
    related = info["related"]
    assert related and all(item["id"] != 1102 for item in related)
    vod_ids = {
        int(v["stream_id"]) for v in client.get(f"{BASE}&action=get_vod_streams").json()
    }
    assert all(item["id"] in vod_ids for item in related if item["type"] == "movie")


def test_film_related_leads_with_its_series():
    info = client.get(f"{BASE}&action=get_vod_info&vod_id=1012").json()["info"]
    assert info["related"][0] == {
        "type": "series",
        "id": 2002,
        "name": "Blender Studio Shorts",
        "cover": info["related"][0]["cover"],
    }


def test_series_info_cast_list_and_related():
    info = client.get(f"{BASE}&action=get_series_info&series_id=2004").json()["info"]
    assert [member["name"] for member in info["cast_list"]] == ["Koro", "Oti"]
    assert all(
        item["id"] != 2004 for item in info["related"] if item["type"] == "series"
    )


def test_every_cast_photo_exists():
    from app.config import BASE_URL
    from app.data import SERIES, VOD_INFO

    art_root = Path(__file__).resolve().parent.parent / "app" / "static" / "art"
    for payload in [*VOD_INFO.values(), *SERIES]:
        for member in payload["cast_list"]:
            if member["photo"]:
                path = member["photo"].removeprefix(f"{BASE_URL}/assets/art/")
                assert (art_root / path).is_file(), member


def test_actor_filmography_by_id_and_name():
    data = client.get(f"{BASE}&action=get_actor_filmography&person_id=9041").json()
    assert data["person"]["name"] == "Halina Reijn"
    titles = {credit["title"]: credit for credit in data["credits"]}
    assert titles["Sintel"]["media_type"] == "movie"
    assert titles["Sintel"]["local_id"] == 1004
    assert titles["Blender Open Movies"]["media_type"] == "tv"
    by_name = client.get(f"{BASE}&action=get_actor_filmography&name=koro").json()
    assert by_name["credits"][0]["local_id"] == 2004


def test_actor_filmography_unknown_person():
    r = client.get(f"{BASE}&action=get_actor_filmography&person_id=1")
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Favorites
# ---------------------------------------------------------------------------

KIDS_VIEWER = "01JDEMOVIEWER0000000000KIDS"


def test_favorites_are_seeded_per_viewer():
    data = client.get(f"{BASE}&action=get_favorites&viewer_id={DEMO_VIEWER}").json()
    types = {favorite["content_type"] for favorite in data}
    assert {"live", "vod", "series"} <= types
    favorited = [favorite["favorited_at"] for favorite in data]
    assert favorited == sorted(favorited, reverse=True)
    live = client.get(
        f"{BASE}&action=get_favorites&viewer_id={DEMO_VIEWER}&content_type=live"
    ).json()
    assert live and all(favorite["content_type"] == "live" for favorite in live)


def test_toggle_favorite_round_trip():
    body = {
        "viewer_id": KIDS_VIEWER,
        "content_type": "vod",
        "stream_id": "1004",
        "favorited": "true",
    }
    r = client.post(f"{BASE}&action=toggle_favorite", json=body)
    assert r.json() == {"favorited": True}
    vods = client.get(
        f"{BASE}&action=get_favorites&viewer_id={KIDS_VIEWER}&content_type=vod"
    ).json()
    sintel = next(favorite for favorite in vods if favorite["stream_id"] == 1004)
    assert sintel["tmdb_id"] == "45745"

    r = client.post(
        f"{BASE}&action=toggle_favorite", json={**body, "favorited": "false"}
    )
    assert r.json() == {"favorited": False}
    vods = client.get(
        f"{BASE}&action=get_favorites&viewer_id={KIDS_VIEWER}&content_type=vod"
    ).json()
    assert all(favorite["stream_id"] != 1004 for favorite in vods)


def test_toggle_favorite_validation():
    r = client.post(
        f"{BASE}&action=toggle_favorite",
        json={"viewer_id": DEMO_VIEWER, "content_type": "music"},
    )
    assert r.status_code == 400
    r = client.post(
        f"{BASE}&action=toggle_favorite",
        json={"viewer_id": DEMO_VIEWER, "content_type": "vod"},
    )
    assert r.status_code == 400
    r = client.post(
        f"{BASE}&action=toggle_favorite",
        json={"viewer_id": "nobody", "content_type": "vod", "stream_id": "1001"},
    )
    assert r.status_code == 404


def test_sync_favorites_unions_and_never_removes():
    before = client.get(f"{BASE}&action=get_favorites&viewer_id={DEMO_VIEWER}").json()
    payload = {
        "viewer_id": DEMO_VIEWER,
        "favorites": [
            {"content_type": "series", "stream_id": 2001},
            {
                "content_type": "aiostreams",
                "aio_item_id": "tt0000001",
                "title": "Addon Title",
            },
            {"content_type": "vod"},
            "not-a-favorite",
        ],
    }
    merged = client.post(f"{BASE}&action=sync_favorites", json=payload).json()
    keys = {
        (favorite["content_type"], favorite["stream_id"] or favorite["aio_item_id"])
        for favorite in merged
    }
    assert {
        (f["content_type"], f["stream_id"] or f["aio_item_id"]) for f in before
    } <= keys
    assert ("series", 2001) in keys
    aio = next(
        favorite for favorite in merged if favorite["content_type"] == "aiostreams"
    )
    assert aio["title"] == "Addon Title"
