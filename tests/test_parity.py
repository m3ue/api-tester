"""
The parity provider (app/parity.py): a deterministic catalogue behind the ``parity`` user, with
the password naming the scenario. It must never change what the public accounts see.
"""

from fastapi.testclient import TestClient

from app import parity
from app.main import app

client = TestClient(app, follow_redirects=False)


def api(scenario: str, action: str, **params) -> object:
    query = "&".join(f"{key}={value}" for key, value in params.items())
    return client.get(
        f"/player_api.php?username=parity&password={scenario}&action={action}&{query}"
    )


def test_unknown_scenario_is_unauthorized():
    assert (
        client.get("/player_api.php?username=parity&password=nope").status_code == 401
    )


def test_panel_answers_like_any_account():
    body = client.get("/player_api.php?username=parity&password=base").json()
    assert body["user_info"]["username"] == "parity"


def test_listings_are_deterministic():
    first = api("base", "get_live_streams").content
    parity.listings.cache_clear()
    assert api("base", "get_live_streams").content == first


def test_base_catalogue_sizes_and_edge_cases():
    live = api("base", "get_live_streams").json()
    vod = api("base", "get_vod_streams").json()
    assert len(live) == parity.LIVE_STREAM_COUNT
    assert len(vod) == parity.VOD_STREAM_COUNT
    assert len(api("base", "get_series").json()) == parity.SERIES_COUNT
    # duplicate names, unicode, missing EPG ids and string-typed TMDB ids are all present
    names = [stream["name"] for stream in live]
    assert len(names) != len(set(names))
    assert any("✓" in name for name in names)
    assert any(stream["epg_channel_id"] is None for stream in live)
    assert {type(movie["tmdb"]) for movie in vod} == {int, str}


def test_category_filter():
    streams = api("base", "get_live_streams", category_id="3").json()
    assert streams and all(stream["category_id"] == "3" for stream in streams)


def test_changed_scenario_renames_removes_and_adds():
    base = {
        c["category_id"]: c["category_name"]
        for c in api("base", "get_live_categories").json()
    }
    changed = {
        c["category_id"]: c["category_name"]
        for c in api("changed", "get_live_categories").json()
    }
    assert changed["7"].endswith("(renamed)") and not base["7"].endswith("(renamed)")
    assert str(parity.LIVE_CATEGORY_COUNT) not in changed
    assert str(parity.LIVE_CATEGORY_COUNT + 1) in changed

    base_ids = {s["stream_id"] for s in api("base", "get_live_streams").json()}
    changed_ids = {s["stream_id"] for s in api("changed", "get_live_streams").json()}
    assert 13 in base_ids and 13 not in changed_ids
    assert changed_ids - base_ids

    base_show = api("base", "get_series_info", series_id=300005).json()
    changed_show = api("changed", "get_series_info", series_id=300005).json()
    assert changed_show["info"]["last_modified"] > base_show["info"]["last_modified"]


def test_faulty_scenario_fails_some_info_calls():
    assert api("faulty", "get_vod_info", vod_id=100037).status_code == 429
    statuses = {
        api("faulty", "get_series_info", series_id=300000 + i).status_code
        for i in range(1, 60)
    }
    assert statuses == {200, 500}
    # the listings stay the base ones
    assert (
        api("faulty", "get_live_streams").content
        == api("base", "get_live_streams").content
    )


def test_info_calls_return_not_found_outside_the_catalogue():
    assert api("base", "get_vod_info", vod_id=5).status_code == 404
    assert api("base", "get_series_info", series_id=5).status_code == 404


def test_m3u_carries_the_attributes_imports_parse():
    body = client.get("/get.php?username=parity&password=base").text
    assert body.startswith("#EXTM3U")
    assert "#EXTVLCOPT:http-user-agent=ParityAgent/1.0" in body
    assert "#KODIPROP:" in body
    assert 'catchup="default"' in body
    assert body.count("#EXTINF") == parity.LIVE_STREAM_COUNT


def test_public_accounts_are_unchanged():
    streams = client.get(
        "/player_api.php?username=testuser&password=testpass&action=get_live_streams"
    ).json()
    assert len(streams) < 100
    assert all(
        "parity.test" not in (stream.get("stream_icon") or "") for stream in streams
    )


def test_stream_checks_answer_by_index():
    def live(stream_id: str, method: str = "head", **params):
        return getattr(client, method)(f"/live/parity/base/{stream_id}", params=params)

    assert live("2.ts").status_code == 200
    assert live("2.ts", method="get").content == parity.TS_PACKETS
    assert live("6.ts").status_code == 404
    assert live("8.ts").status_code == 500
    assert live("31.ts").headers["location"] == "?hop=1"
    assert live("31.ts", hop=1).status_code == 200
    assert live("59.ts", hop=9).headers["location"] == "?hop=10"
    assert parity.stream_check("53.ts", 0) == (200, None, parity.SLOW_SECONDS)
    assert live("abc").status_code == 404


def test_public_live_streams_still_redirect_to_hls():
    response = client.get("/live/demo/demo/1.ts")
    assert response.status_code in (302, 401)
