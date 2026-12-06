"""
Parity AIOStreams: a deterministic stand-in for an AIOStreams instance (a Stremio addon) and the
public Stremio meta addons (Cinemeta, Kitsu) m3u-editor falls back to.

The http suite's AIOStreams integration has its manifest at `/aio/manifest.json` here, and the
editor's `STREMIO_CINEMETA_URL` / `STREMIO_KITSU_URL` point at `/cinemeta` and `/kitsu`.

- Catalogs echo their type, id and extra (`skip=...&search=...`) back in each item's name;
  catalog `broken` answers 500.
- Meta: `tt1000001` (a series with videos) and `tt1000002` come from the instance itself;
  `tt2000002` is a 404 there and comes from Cinemeta; `tt3000003` is a 200 error envelope there
  and nowhere else; `kitsu:` ids are a 404 there and come from Kitsu.
- Streams: candidates with several URL shapes (a known video extension, an unknown one, none,
  a magnet, a missing, empty and non-string URL); `tt9999999` answers 500.
"""

from __future__ import annotations


def _meta(kind: str, item_id: str, source: str) -> dict:
    meta = {
        "id": item_id,
        "type": kind,
        "name": f"{source} {item_id}",
        "poster": f"https://img.aio.test/{item_id}.jpg",
        "description": "Ünïcode / slashes",
        "imdbRating": "7.5",
        "runtime": "22 min",
        "genres": ["Drama", "Comedy"],
        "cast_list": [
            {
                "id": 1,
                "name": "Lead",
                "character": "Hero",
                "photo": "https://image.tmdb.org/t/p/w185/lead.jpg",
            },
            {"id": 2, "name": "No Photo", "character": "Extra", "photo": None},
            "junk",
        ],
        "clearlogo": "https://image.tmdb.org/t/p/original/logo.svg",
        "links": [
            {
                "category": "imdb",
                "name": item_id,
                "url": f"https://imdb.test/title/{item_id}",
            }
        ],
        "rating": 8.0,
    }
    if kind == "series":
        meta["videos"] = [
            {
                "id": f"{item_id}:1:1",
                "season": 1,
                "episode": 1,
                "title": "Pilot",
                "moviedb_id": 501,
            },
            {"id": f"{item_id}:1:2", "season": 1, "episode": 2, "title": "Second"},
        ]
    return {"meta": meta}


def catalog(kind: str, catalog_id: str, extra: str) -> tuple[int, object]:
    if catalog_id == "broken":
        return 500, {"err": "boom"}
    return 200, {
        "metas": [
            {
                "id": f"tt100000{index}",
                "type": kind,
                "name": f"{kind}/{catalog_id}/{extra or '-'} #{index}",
                "poster": f"https://img.aio.test/{index}.jpg",
            }
            for index in (1, 2)
        ],
        "hasMore": True,
        "empty": {},
    }


def meta(kind: str, item_id: str) -> tuple[int, object]:
    if item_id in ("tt1000001", "tt1000002"):
        return 200, _meta(kind, item_id, "AIO")
    if item_id == "tt3000003":
        return 200, {"success": False, "error": "no meta addon"}
    return 404, {"err": "No addon to handle meta resource"}


def streams(kind: str, item_id: str) -> tuple[int, object]:
    if item_id == "tt9999999":
        return 500, {"err": "boom"}
    return 200, {
        "streams": [
            {
                "name": f"{item_id} 4K",
                "url": "https://debrid.test/dl/Movie.Name.2160p.MKV?token=secret.mp4",
            },
            {
                "name": "MP4",
                "url": "https://debrid.test/dl/video.mp4",
                "behaviorHints": {"filename": "video.mp4"},
            },
            {"name": "Unknown", "url": "https://debrid.test/play.php?id=1"},
            {"name": "Bare", "url": "https://debrid.test/stream/abc"},
            {"name": "Magnet", "url": "magnet:?xt=urn:btih:abc&dn=file.mp4"},
            {"name": "Info only", "externalUrl": "https://info.test"},
            {"name": "Empty", "url": ""},
            {"name": "Number", "url": 42},
        ],
        "cacheMaxAge": 60,
    }


def respond(path: str) -> tuple[int, object]:
    """The instance's status and JSON answer to one addon request (`{resource}/...json`)."""
    parts = path.strip("/").split("/")
    if not parts[-1].endswith(".json"):
        return 404, {"err": "not found"}
    parts[-1] = parts[-1][: -len(".json")]
    if parts[0] == "manifest" and len(parts) == 1:
        return 200, {
            "id": "parity.aio",
            "name": "Parity AIO",
            "resources": ["catalog", "meta", "stream"],
        }
    if parts[0] == "catalog" and len(parts) in (3, 4):
        return catalog(parts[1], parts[2], parts[3] if len(parts) == 4 else "")
    if parts[0] == "meta" and len(parts) == 3:
        return meta(parts[1], parts[2])
    if parts[0] == "stream" and len(parts) == 3:
        return streams(parts[1], parts[2])
    return 404, {"err": "not found"}


def public_meta(addon: str, path: str) -> tuple[int, object]:
    """A public Stremio meta addon's answer (`meta/{type}/{id}.json`)."""
    parts = path.strip("/").split("/")
    if len(parts) != 3 or parts[0] != "meta" or not parts[2].endswith(".json"):
        return 404, {"err": "not found"}
    kind, item_id = parts[1], parts[2][: -len(".json")]
    if addon == "cinemeta" and item_id == "tt2000002":
        return 200, _meta(kind, item_id, "Cinemeta")
    if addon == "kitsu" and item_id.startswith("kitsu:"):
        return 200, _meta(kind, item_id, "Kitsu")
    return 404, {"err": "not found"}
