"""
M3U API Tester — Xtream Codes compatible mock API.

Endpoints
─────────
GET /player_api.php  — Main Xtream API (action dispatched via ?action=)
GET /get.php         — M3U playlist download
GET /live/{u}/{p}/{id}.{ext}   — Live stream redirect
GET /movie/{u}/{p}/{id}.{ext}  — VOD redirect
GET /series/{u}/{p}/{id}.{ext} — Series episode redirect
GET /assets/channel-icon/{id}.png - Generated live-channel logo (see app/icons.py)
GET /assets/art/{key}/{file}   - Self-hosted posters, backdrops, logos (tools/build_art.py)
GET /                - Welcome text
GET /health          - Health check (Render, uptime monitors)
GET /System/Info/Public, /Library/VirtualFolders, /Users, /Items, /Users/{u}/Items/{id},
    /Shows/{id}/Seasons, /Shows/{id}/Episodes - Parity Emby/Jellyfin server (app/media_server.py)
GET /tmdb/3/{path}   - Parity TMDB API (app/tmdb.py)
GET/POST /arr/{scenario}/api/v3/{path} - Parity Radarr/Sonarr (app/arr.py)
GET /espn/{sport}/{slug}/{endpoint} - Parity ESPN site API (app/espn.py)
GET /aio/{path}, /cinemeta/{path}, /kitsu/{path} - Parity AIOStreams + Stremio meta addons (app/aiostreams.py)
ANY /m3u-proxy-api/{path} - Parity m3u-proxy API (app/m3u_proxy.py)
"""

from __future__ import annotations

import asyncio
import base64
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import (
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)

from app.config import (
    ACCOUNT_EXPIRY,
    BASE_URL,
    MAX_CONNECTIONS,
    SERVER_TIMEZONE,
    VALID_CREDENTIALS,
)
from app import (
    aiostreams,
    arr,
    m3u_proxy,
    cache_source,
    espn,
    favorites,
    media_server,
    parity,
    plex,
    progress,
    tmdb,
    webdav,
    webhook,
)
from app.data import (
    DEFAULT_VOD_SOURCE,
    EPISODE_SOURCES,
    LIVE_CATEGORIES,
    LIVE_STREAMS,
    LIVE_STREAMS_BY_ID,
    SERIES,
    SERIES_BY_ID,
    SERIES_CATEGORIES,
    SERIES_INFO,
    VOD_BY_ID,
    VOD_CATEGORIES,
    VOD_INFO,
    VOD_STREAMS,
    LIVE_HLS_URL,
    actor_filmography,
)
from app.epg import get_day_epg, get_full_epg, get_short_epg, get_xmltv
from app.icons import generate_channel_icon

app = FastAPI(
    title="M3U API Tester",
    description="Xtream Codes compatible mock API for IPTV app testing.",
    version="1.0.0",
)

_ART_DIR = Path(__file__).parent / "static" / "art"
app.mount("/assets/art", StaticFiles(directory=_ART_DIR, check_dir=False), name="art")


@app.middleware("http")
async def _cache_art(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/assets/art/") and response.status_code == 200:
        response.headers["Cache-Control"] = "public, max-age=604800"
    return response


# ---------------------------------------------------------------------------
# Auth helper
# ---------------------------------------------------------------------------


def _check_auth(username: str | None, password: str | None) -> bool:
    if not username or not password:
        return False
    return VALID_CREDENTIALS.get(username) == password or parity.is_parity(
        username, password
    )


def _unauth() -> JSONResponse:
    return JSONResponse({"error": "Unauthorized"}, status_code=401)


async def _body_fields(request: Request) -> dict:
    """POST fields from a JSON body (the app) or a form body (other clients)."""
    if request.method != "POST":
        return {}
    raw = await request.body()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except ValueError:
        form = await request.form()
        return dict(form)


def _missing_creds() -> JSONResponse:
    return JSONResponse(
        {"error": "Unauthorized - Missing credentials"}, status_code=401
    )


# ---------------------------------------------------------------------------
# User / server info builders
# ---------------------------------------------------------------------------


def _user_info(username: str, password: str) -> dict:
    return {
        "username": username,
        "password": password,
        "message": "Welcome to the M3U API Tester — test credentials only.",
        "auth": 1,
        "status": "Active",
        "exp_date": str(ACCOUNT_EXPIRY),
        "is_trial": "0",
        "active_cons": "0",
        "created_at": "1700000000",
        "max_connections": str(MAX_CONNECTIONS),
        "allowed_output_formats": ["m3u8", "ts", "mp4"],
    }


def _server_info() -> dict:
    from urllib.parse import urlparse

    parsed = urlparse(BASE_URL)
    return {
        "url": parsed.hostname or "localhost",
        "port": str(parsed.port or ("443" if parsed.scheme == "https" else "80")),
        "https_port": "443",
        "server_protocol": parsed.scheme or "https",
        "rtmp_port": "8001",
        "timezone": SERVER_TIMEZONE,
        "timestamp_now": int(time.time()),
        "time_now": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "process": True,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/", response_class=PlainTextResponse)
async def root():
    return "M3U API Tester is running. Use /player_api.php to connect."


@app.api_route("/player_api.php", methods=["GET", "POST"])
async def player_api(
    request: Request,
    username: str | None = Query(default=None),
    password: str | None = Query(default=None),
    action: str | None = Query(default=None),
    category_id: str | None = Query(default=None),
    series_id: int | None = Query(default=None),
    vod_id: str | None = Query(default=None),
    stream_id: str | None = Query(default=None),
    stream_ids: str | None = Query(default=None),
    limit: int = Query(default=4),
    date: str | None = Query(default=None),
    details: str | None = Query(default=None),
    viewer_id: str | None = Query(default=None),
    content_type: str | None = Query(default=None),
    type: str | None = Query(default=None),
) -> Response:
    if not username or not password:
        return _missing_creds()
    if not _check_auth(username, password):
        return _unauth()

    now = datetime.now(timezone.utc)
    act = action or "panel"

    # ── parity provider (backend testing; see app/parity.py) ───────────────
    if parity.is_parity(username, password) and act not in (
        "panel",
        "get_user_info",
        "get_account_info",
        "get_server_info",
        "",
    ):
        return _parity_response(act, password, category_id, series_id, vod_id)

    # ── panel / user info / server info ────────────────────────────────────
    if act in ("panel", "get_user_info", "get_account_info", "get_server_info", ""):
        return JSONResponse(
            {
                "user_info": _user_info(username, password),
                "server_info": _server_info(),
                "m3u_editor": {
                    "version": "1.0.0",
                    "features": ["viewers", "progress"],
                },
            }
        )

    # ── live categories ────────────────────────────────────────────────────
    if act == "get_live_categories":
        return JSONResponse(LIVE_CATEGORIES)

    # ── VOD categories ─────────────────────────────────────────────────────
    if act == "get_vod_categories":
        return JSONResponse(VOD_CATEGORIES)

    # ── series categories ──────────────────────────────────────────────────
    if act == "get_series_categories":
        return JSONResponse(SERIES_CATEGORIES)

    # ── live streams ───────────────────────────────────────────────────────
    if act == "get_live_streams":
        streams = LIVE_STREAMS
        if category_id and category_id != "all":
            streams = [s for s in streams if s["category_id"] == category_id]
        # Inject dynamic stream URL so the client can also derive it
        result = []
        for s in streams:
            entry = dict(s)
            entry["thumbnail"] = entry["stream_icon"]
            result.append(entry)
        return JSONResponse(result)

    # ── VOD streams ────────────────────────────────────────────────────────
    if act == "get_vod_streams":
        streams = VOD_STREAMS
        if category_id and category_id != "all":
            streams = [v for v in streams if v["category_id"] == category_id]
        return JSONResponse(streams)

    # ── series list ────────────────────────────────────────────────────────
    if act == "get_series":
        series = SERIES
        if category_id and category_id != "all":
            series = [s for s in series if s["category_id"] == category_id]
        return JSONResponse(series)

    # ── series info ────────────────────────────────────────────────────────
    if act == "get_series_info":
        if not series_id:
            return JSONResponse(
                {"error": "series_id parameter is required for get_series_info action"},
                status_code=400,
            )
        meta = SERIES_BY_ID.get(series_id)
        if not meta:
            return JSONResponse(
                {"error": "Series not found or not enabled"}, status_code=404
            )
        detail = SERIES_INFO.get(series_id, {"seasons": [], "episodes": {}})
        series_info_payload = {
            "name": meta["name"],
            "cover": meta["cover"],
            "plot": meta["plot"],
            "cast": meta["cast"],
            "director": meta["director"],
            "genre": meta["genre"],
            "releaseDate": meta["releaseDate"],
            "last_modified": meta["last_modified"],
            "rating": meta["rating"],
            "rating_5based": meta["rating_5based"],
            "backdrop_path": meta["backdrop_path"],
            "clearlogo": meta["clearlogo"],
            "cast_list": meta["cast_list"],
            "related": meta["related"],
            "tmdb": meta["tmdb"],
            "tmdb_id": meta["tmdb_id"],
            "youtube_trailer": meta["youtube_trailer"],
            "episode_run_time": meta["episode_run_time"],
            "category_id": meta["category_id"],
        }
        # episodes keyed by season number (string keys for Xtream compat)
        episodes_by_season = {
            str(season_num): eps for season_num, eps in detail["episodes"].items()
        }
        return JSONResponse(
            {
                "info": series_info_payload,
                "episodes": episodes_by_season if episodes_by_season else {},
                "seasons": detail["seasons"],
            }
        )

    # ── VOD info ───────────────────────────────────────────────────────────
    if act == "get_vod_info":
        if not vod_id:
            return JSONResponse(
                {"error": "vod_id parameter is required for get_vod_info action"},
                status_code=400,
            )
        vod = VOD_BY_ID.get(str(vod_id))
        if not vod:
            return JSONResponse({"error": "VOD not found"}, status_code=404)
        info = VOD_INFO.get(str(vod_id), {})
        movie_data = {
            "stream_id": vod["stream_id"],
            "name": vod["name"],
            "title": vod["title"],
            "year": vod["year"],
            "added": vod["added"],
            "category_id": vod["category_id"],
            "category_ids": vod["category_ids"],
            "container_extension": vod["container_extension"],
            "custom_sid": vod["custom_sid"],
            "direct_source": vod["direct_source"],
        }
        # Return at root level AND nested (compatibility with buggy players)
        return JSONResponse({**info, "info": info, "movie_data": movie_data})

    # ── short EPG ──────────────────────────────────────────────────────────
    if act == "get_short_epg":
        if not stream_id:
            return JSONResponse(
                {"error": "stream_id parameter is required for get_short_epg action"},
                status_code=400,
            )
        channel = LIVE_STREAMS_BY_ID.get(str(stream_id))
        if not channel:
            return JSONResponse({"error": "Channel not found"}, status_code=404)
        epg_id = channel.get("epg_channel_id", "")
        listings = get_short_epg(epg_id, now, limit=limit)
        return JSONResponse({"epg_listings": listings})

    # ── full EPG (simple data table) ───────────────────────────────────────
    if act == "get_simple_data_table":
        if not stream_id:
            return JSONResponse(
                {
                    "error": "stream_id parameter is required for get_simple_data_table action"
                },
                status_code=400,
            )
        channel = LIVE_STREAMS_BY_ID.get(str(stream_id))
        if not channel:
            return JSONResponse({"error": "Channel not found"}, status_code=404)
        epg_id = channel.get("epg_channel_id", "")
        raw = get_full_epg(epg_id, now)
        # simple_data_table encodes title + description in base64
        listings = []
        for entry in raw:
            encoded = dict(entry)
            encoded["title"] = base64.b64encode(entry["title"].encode()).decode()
            encoded["description"] = base64.b64encode(
                entry["description"].encode()
            ).decode()
            listings.append(encoded)
        return JSONResponse({"epg_listings": listings})

    # ── viewers / progress (m3u-editor extensions) ────────────────────────
    # Fixed demo viewers; progress is kept in memory (see app/progress.py).
    if act == "get_viewers":
        return JSONResponse(progress.VIEWERS)

    if act == "create_viewer":
        # Viewers are fixed on this server; hand back the default one.
        return JSONResponse(progress.VIEWERS[0])

    if act in (
        "get_progress",
        "get_series_progress",
        "get_recently_watched",
        "update_progress",
    ):
        fields = await _body_fields(request)
        viewer = viewer_id or fields.get("viewer_id")
        if not progress.known_viewer(viewer):
            return JSONResponse({"error": "Viewer not found"}, status_code=404)

        if act == "get_progress":
            return JSONResponse(
                progress.get_progress(viewer, content_type or "vod", stream_id or "")
            )
        if act == "get_series_progress":
            return JSONResponse(progress.get_series_progress(viewer, series_id or 0))
        if act == "get_recently_watched":
            return JSONResponse(
                progress.get_recently_watched(viewer, type, max(1, min(limit, 50)))
            )
        if not progress.update_progress(viewer, fields):
            return JSONResponse({"error": "Invalid progress"}, status_code=422)
        return JSONResponse({"status": "ok"})

    # ── favorites (m3u-editor extension, in memory like progress) ─────────
    if act in ("get_favorites", "toggle_favorite", "sync_favorites"):
        fields = await _body_fields(request)
        viewer = viewer_id or fields.get("viewer_id")
        if act == "toggle_favorite":
            # Validated before the viewer, as m3u-editor does.
            merged = {**request.query_params, **fields}
            if merged.get("content_type") not in favorites.CONTENT_TYPES:
                return JSONResponse(
                    {
                        "error": "content_type must be one of live, vod, series, aiostreams"
                    },
                    status_code=400,
                )
        if not progress.known_viewer(viewer):
            return JSONResponse({"error": "Viewer not found"}, status_code=404)

        if act == "get_favorites":
            return JSONResponse(
                favorites.get_favorites(
                    viewer,
                    content_type or fields.get("content_type"),
                    request.query_params.get("imdb_id") or fields.get("imdb_id"),
                )
            )
        if act == "toggle_favorite":
            favorited, error = favorites.toggle_favorite(viewer, merged)
            if error:
                return JSONResponse({"error": error}, status_code=400)
            return JSONResponse({"favorited": favorited})
        items = fields.get("favorites", [])
        if not isinstance(items, list):
            return JSONResponse(
                {"error": "favorites must be an array"}, status_code=400
            )
        return JSONResponse(favorites.sync_favorites(viewer, items))

    # ── EPG batch (multiple channels at once) ─────────────────────────────
    # Like m3u-editor: one whole UTC day per call (`date`, default today);
    # `limit` is accepted but ignored.
    if act == "get_epg_batch":
        try:
            day = (
                datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                if date
                else now
            )
        except ValueError:
            return JSONResponse({"error": "Invalid date"}, status_code=400)
        with_details = details in ("1", "true")
        ids = [s.strip() for s in (stream_ids or "").split(",") if s.strip()]
        result: dict[str, list] = {}
        for sid in ids[:100]:
            channel = LIVE_STREAMS_BY_ID.get(sid)
            if channel:
                epg_id = channel.get("epg_channel_id", "")
                result[sid] = get_day_epg(epg_id, day, now, details=with_details)
        return JSONResponse(result)

    # ── actor filmography (m3u-editor extension) ──────────────────────────
    if act == "get_actor_filmography":
        person_id = request.query_params.get("person_id")
        filmography = actor_filmography(
            int(person_id) if person_id and person_id.isdigit() else None,
            request.query_params.get("name"),
        )
        if filmography is None:
            return JSONResponse({"error": "Person not found"}, status_code=404)
        return JSONResponse(filmography)

    # ── M3U plus (redirect to get.php) ────────────────────────────────────
    if act == "m3u_plus":
        return RedirectResponse(
            url=f"{BASE_URL}/get.php?username={username}&password={password}&type=m3u_plus",
            status_code=302,
        )

    return JSONResponse({"error": "Invalid action"}, status_code=400)


# ---------------------------------------------------------------------------
# M3U playlist endpoint
# ---------------------------------------------------------------------------


def _parity_response(
    act: str,
    scenario: str,
    category_id: str | None,
    series_id: int | None,
    vod_id: str | None,
) -> Response:
    data = parity.listings(scenario)
    listing = {
        "get_live_categories": "live_categories",
        "get_vod_categories": "vod_categories",
        "get_series_categories": "series_categories",
    }.get(act)
    if listing:
        return JSONResponse(data[listing])
    streams = {
        "get_live_streams": "live_streams",
        "get_vod_streams": "vod_streams",
        "get_series": "series",
    }.get(act)
    if streams:
        return JSONResponse(parity.filtered(data[streams], category_id))
    if act == "get_vod_info":
        status, body = parity.vod_info(scenario, vod_id or "")
    elif act == "get_series_info":
        status, body = parity.series_info(scenario, series_id or 0)
    else:
        return JSONResponse([])
    if isinstance(body, str):
        return PlainTextResponse(body, status_code=status)
    return JSONResponse(body, status_code=status)


@app.get("/get.php", response_class=PlainTextResponse)
async def get_m3u(
    username: str | None = Query(default=None),
    password: str | None = Query(default=None),
    type: str | None = Query(default="m3u_plus"),
    output: str | None = Query(default="ts"),
):
    if not username or not password:
        return PlainTextResponse("Unauthorized", status_code=401)
    if not _check_auth(username, password):
        return PlainTextResponse("Unauthorized", status_code=401)

    if parity.is_parity(username, password):
        return PlainTextResponse(
            parity.m3u(password, BASE_URL), media_type="application/x-mpegurl"
        )

    lines = ["#EXTM3U"]

    for s in LIVE_STREAMS:
        stream_url = f"{BASE_URL}/live/{username}/{password}/{s['stream_id']}.ts"
        lines.append(
            f'#EXTINF:-1 tvg-id="{s["epg_channel_id"]}" '
            f'tvg-name="{s["name"]}" '
            f'tvg-logo="{s["stream_icon"]}" '
            f'group-title="{_cat_name(s["category_id"], LIVE_CATEGORIES)}",'
            f"{s['name']}"
        )
        lines.append(stream_url)

    for v in VOD_STREAMS:
        stream_url = f"{BASE_URL}/movie/{username}/{password}/{v['stream_id']}.{v['container_extension']}"
        lines.append(
            f'#EXTINF:-1 tvg-id="" '
            f'tvg-name="{v["name"]}" '
            f'tvg-logo="{v["stream_icon"]}" '
            f'group-title="{_cat_name(v["category_id"], VOD_CATEGORIES)}",'
            f"{v['name']}"
        )
        lines.append(stream_url)

    return PlainTextResponse("\n".join(lines), media_type="application/x-mpegurl")


@app.api_route("/xmltv.php", methods=["GET", "HEAD"])
async def get_xmltv_guide(
    username: str | None = Query(default=None),
    password: str | None = Query(default=None),
):
    """The guide as XMLTV, where Xtream clients (and m3u-editor's "auto fetch EPG") look for it."""
    if not _check_auth(username, password):
        return PlainTextResponse("Unauthorized", status_code=401)
    return Response(
        get_xmltv(LIVE_STREAMS, datetime.now(timezone.utc)),
        media_type="application/xml",
    )


def _cat_name(category_id: str, categories: list[dict]) -> str:
    for c in categories:
        if c["category_id"] == category_id:
            return c["category_name"]
    return "Uncategorized"


# ---------------------------------------------------------------------------
# m3u-editor TV API stubs (called by the Flutter app on boot)
# ---------------------------------------------------------------------------


@app.get("/api/tv/{username}/{password}/notifications")
async def tv_notifications(username: str, password: str):
    if not _check_auth(username, password):
        return _unauth()
    return JSONResponse({"notifications": [], "reverb": {}, "available_channels": []})


@app.post("/api/tv/{username}/{password}/notifications/{notification_id}/read")
async def tv_notification_read(username: str, password: str, notification_id: str):
    if not _check_auth(username, password):
        return _unauth()
    return JSONResponse({"status": "ok"})


# ---------------------------------------------------------------------------
# Stream redirect endpoints
# ---------------------------------------------------------------------------


@app.api_route("/live/{username}/{password}/{stream_id}", methods=["GET", "HEAD"])
async def live_stream(username: str, password: str, stream_id: str, hop: int = 0):
    """
    Strips the file extension from stream_id and redirects to the HLS source.
    Some IPTV clients append .ts or .m3u8 to the stream ID.
    """
    if not _check_auth(username, password):
        return _unauth()

    # Parity provider: deterministic answers for channel checks (see parity.stream_check)
    if parity.is_parity(username, password):
        status, location, delay = parity.stream_check(stream_id, hop)
        if delay:
            await asyncio.sleep(delay)
        if location is not None:
            return RedirectResponse(url=location, status_code=status)
        if status != 200:
            return Response(status_code=status)
        return Response(content=parity.TS_PACKETS, media_type="video/mp2t")

    # Strip extension
    base_id = stream_id.split(".")[0]
    channel = LIVE_STREAMS_BY_ID.get(base_id)
    target = channel["direct_source"] if channel else LIVE_HLS_URL
    return RedirectResponse(url=target, status_code=302)


@app.get("/movie/{username}/{password}/{stream_id}")
async def movie_stream(username: str, password: str, stream_id: str):
    if not _check_auth(username, password):
        return _unauth()

    base_id = stream_id.split(".")[0]
    vod = VOD_BY_ID.get(base_id)
    if vod:
        return RedirectResponse(url=vod["direct_source"], status_code=302)
    return RedirectResponse(url=DEFAULT_VOD_SOURCE, status_code=302)


@app.get("/series/{username}/{password}/{episode_id}")
async def series_stream(username: str, password: str, episode_id: str):
    if not _check_auth(username, password):
        return _unauth()

    base_id = episode_id.split(".")[0]
    url = EPISODE_SOURCES.get(base_id)
    if not url:
        url = DEFAULT_VOD_SOURCE
    return RedirectResponse(url=url, status_code=302)


# ---------------------------------------------------------------------------
# Generated assets
# ---------------------------------------------------------------------------


@app.get("/assets/channel-icon/{stream_id}.png")
async def channel_icon(stream_id: str):
    channel = LIVE_STREAMS_BY_ID.get(stream_id)
    if not channel:
        return Response(status_code=404)
    png_bytes = generate_channel_icon(channel["name"], channel["category_id"])
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=604800, immutable"},
    )


# ---------------------------------------------------------------------------
# Parity media server (Emby/Jellyfin API, see app/media_server.py)
# ---------------------------------------------------------------------------


def _media_server_scenario(request: Request) -> str | None:
    return media_server.scenario(dict(request.headers), dict(request.query_params))


def _media_server_unauthorized() -> JSONResponse:
    return JSONResponse({"error": "unauthorized"}, status_code=401)


@app.get("/Items/{item_id}/Images/{image_type}")
async def media_server_image(item_id: str, image_type: str):
    """Artwork for the image proxy parity cases: a generated logo, a 404, or a 500."""
    if item_id == "missing":
        return Response(status_code=404)
    if item_id == "broken":
        return Response(status_code=500)
    return Response(
        content=generate_channel_icon(f"{item_id} {image_type}", "1"),
        media_type="image/png",
    )


@app.get("/System/Info/Public")
async def media_server_info():
    return {"ServerName": "Parity Media Server", "Version": "4.9.0.0", "Id": "parity"}


@app.get("/Library/VirtualFolders")
async def media_server_libraries(request: Request):
    return (
        media_server.LIBRARIES
        if _media_server_scenario(request)
        else _media_server_unauthorized()
    )


@app.get("/Users")
async def media_server_users(request: Request):
    if not _media_server_scenario(request):
        return _media_server_unauthorized()
    return [
        {"Id": "user-viewer", "Name": "viewer", "Policy": {"IsAdministrator": False}},
        {"Id": "user-admin", "Name": "admin", "Policy": {"IsAdministrator": True}},
    ]


@app.get("/Items")
async def media_server_items(request: Request):
    if not (scenario := _media_server_scenario(request)):
        return _media_server_unauthorized()
    return media_server.items(scenario, dict(request.query_params))


@app.get("/Users/{user_id}/Items/{item_id}")
async def media_server_item(request: Request, user_id: str, item_id: str):
    if not _media_server_scenario(request):
        return _media_server_unauthorized()
    details = media_server.series_details(item_id)
    return (
        details
        if details is not None
        else JSONResponse({"error": "not found"}, status_code=404)
    )


@app.get("/Shows/{series_id}/Seasons")
async def media_server_seasons(request: Request, series_id: str):
    if not (scenario := _media_server_scenario(request)):
        return _media_server_unauthorized()
    status, body = media_server.seasons(scenario, series_id)
    return JSONResponse(body, status_code=status)


@app.get("/Shows/{series_id}/Episodes")
async def media_server_episodes(
    request: Request, series_id: str, SeasonId: str | None = None
):
    if not (scenario := _media_server_scenario(request)):
        return _media_server_unauthorized()
    status, body = media_server.episodes(scenario, series_id, SeasonId)
    return JSONResponse(body, status_code=status)


# ---------------------------------------------------------------------------
# Parity Plex server (Plex API, see app/plex.py)
# ---------------------------------------------------------------------------


@app.get("/library/{path:path}")
async def parity_plex(request: Request, path: str):
    scenario = plex.scenario(dict(request.headers), dict(request.query_params))
    if scenario is None:
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    status, body = plex.respond(scenario, f"/library/{path}")
    return JSONResponse(body, status_code=status)


# ---------------------------------------------------------------------------
# Parity WebDAV server (see app/webdav.py)
# ---------------------------------------------------------------------------


def _webdav_scenario(request: Request) -> str | None:
    authorization = request.headers.get("authorization", "")
    if not authorization.startswith("Basic "):
        return None
    try:
        username, _, password = (
            base64.b64decode(authorization[6:]).decode().partition(":")
        )
    except ValueError:
        return None
    return password if webdav.is_authorized(username, password) else None


def _webdav_unauthorized() -> Response:
    return Response(
        status_code=401, headers={"WWW-Authenticate": 'Basic realm="parity"'}
    )


@app.get("/parity/cache/{kind}/{name}")
async def parity_cache_source(kind: str, name: str, request: Request):
    """A cached content download's source (see app/cache_source.py)."""
    return cache_source.respond(kind, name, request)


@app.api_route("/parity/webhook/{kind}", methods=["GET", "POST"])
async def parity_webhook(kind: str, request: Request):
    """A post process webhook (see app/webhook.py)."""
    return await webhook.respond(kind, request)


@app.get("/parity/webdav-tree/{scenario}")
async def parity_webdav_tree(scenario: str):
    """The WebDAV tree's files, for the local media parity library to write to disk."""
    if scenario not in webdav.SCENARIOS:
        return JSONResponse({"error": "unknown scenario"}, status_code=404)
    return webdav.files(scenario)


@app.api_route("/", methods=["PROPFIND"])
async def parity_webdav_root(request: Request):
    if not (scenario := _webdav_scenario(request)):
        return _webdav_unauthorized()
    return Response(
        webdav.propfind(scenario, ""),
        status_code=207,
        media_type="application/xml; charset=utf-8",
    )


for _folder in webdav.TOP_FOLDERS:

    @app.api_route(f"/{_folder}", methods=["PROPFIND", "GET"])
    @app.api_route(f"/{_folder}/{{path:path}}", methods=["PROPFIND", "GET"])
    async def parity_webdav(request: Request, path: str = "", folder: str = _folder):
        if not (scenario := _webdav_scenario(request)):
            return _webdav_unauthorized()
        target = f"{folder}/{path}".rstrip("/")
        if request.method == "GET":
            body = webdav.content(scenario, target)
            return (
                Response(body, media_type="application/octet-stream")
                if body is not None
                else Response(status_code=404)
            )
        listing = webdav.propfind(scenario, target)
        if listing is None:
            return Response(status_code=404)
        return Response(
            listing, status_code=207, media_type="application/xml; charset=utf-8"
        )


# ---------------------------------------------------------------------------
# Parity TMDB API (see app/tmdb.py)
# ---------------------------------------------------------------------------


@app.get("/tmdb/3/{path:path}")
async def parity_tmdb(request: Request, path: str):
    status, body = tmdb.respond(path, dict(request.query_params))
    return JSONResponse(body, status_code=status)


# ---------------------------------------------------------------------------
# Parity Radarr/Sonarr (see app/arr.py)
# ---------------------------------------------------------------------------


@app.api_route("/arr/{scenario}/api/v3/{path:path}", methods=["GET", "POST"])
async def parity_arr(request: Request, scenario: str, path: str):
    try:
        body = await request.json() if request.method == "POST" else None
    except ValueError:
        body = None
    status, answer = arr.respond(
        scenario,
        request.method,
        path,
        dict(request.query_params),
        {name.lower(): value for name, value in request.headers.items()},
        body,
    )
    return JSONResponse(answer, status_code=status)


# ---------------------------------------------------------------------------
# Parity ESPN (see app/espn.py)
# ---------------------------------------------------------------------------


@app.get("/espn/{path:path}")
async def parity_espn(request: Request, path: str):
    status, answer = espn.respond(path, dict(request.query_params))
    return JSONResponse(answer, status_code=status)


# ---------------------------------------------------------------------------
# Parity AIOStreams and the public Stremio meta addons (see app/aiostreams.py)
# ---------------------------------------------------------------------------


@app.get("/aio/{path:path}")
async def parity_aiostreams(path: str):
    status, answer = aiostreams.respond(path)
    return JSONResponse(answer, status_code=status)


@app.get("/cinemeta/{path:path}")
async def parity_cinemeta(path: str):
    status, answer = aiostreams.public_meta("cinemeta", path)
    return JSONResponse(answer, status_code=status)


@app.get("/kitsu/{path:path}")
async def parity_kitsu(path: str):
    status, answer = aiostreams.public_meta("kitsu", path)
    return JSONResponse(answer, status_code=status)


# ---------------------------------------------------------------------------
# Parity m3u-proxy API (see app/m3u_proxy.py)
# ---------------------------------------------------------------------------


@app.get("/m3u-proxy-api/_log")
async def parity_m3u_proxy_log():
    return JSONResponse(m3u_proxy.read_log())


@app.post("/m3u-proxy-api/_reset")
async def parity_m3u_proxy_reset():
    m3u_proxy.reset()
    return {"reset": True}


@app.get("/m3u-proxy-api/broadcast/{network_id}/live.m3u8")
async def parity_m3u_proxy_broadcast(network_id: str):
    """A DVR broadcast's live playlist (relative segment names, one CRLF line), or none."""
    if network_id.startswith("gone"):
        return JSONResponse({"detail": "Broadcast not found"}, status_code=404)
    playlist = (
        "#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:6\n#EXT-X-MEDIA-SEQUENCE:1\n"
        "#EXTINF:6.0,\nlive000001.ts\r\n#EXTINF:6.0,\nlive000002.ts\n#EXTINF:6.0,\nother.ts\n"
    )
    return Response(content=playlist, media_type="application/vnd.apple.mpegurl")


@app.api_route("/m3u-proxy-api/{path:path}", methods=["GET", "POST", "DELETE"])
async def parity_m3u_proxy(request: Request, path: str):
    status, answer = m3u_proxy.respond(
        request.method, path, dict(request.query_params), await request.body()
    )
    return JSONResponse(answer, status_code=status)


# ---------------------------------------------------------------------------
# Health check (render.yaml healthCheckPath)
# ---------------------------------------------------------------------------


@app.api_route("/health", methods=["GET", "HEAD"])
async def health():
    return {"status": "ok", "timestamp": int(time.time())}
