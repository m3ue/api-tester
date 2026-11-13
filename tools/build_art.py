"""
Build the self-hosted artwork served from /assets/art/.

Everything is fetched once from Wikimedia Commons (all CC BY or public domain,
see the Credits section of the README), resized, and committed under
app/static/art/, so the running server never hotlinks a third party.
Hotlinking Commons from the app failed intermittently: Wikimedia answers
bot-like clients (the app's dart:io User-Agent included) with
`429 Your bot is making too many requests`, which left posters blank until a
later reload.

Commons renders a still from any second of a hosted video via its
`seek=` thumbnail parameter, which is how the backdrops and episode stills are
pulled from the films themselves without downloading the videos.

Usage (from the repo root; re-running only fetches what's missing):

    .venv/bin/python tools/build_art.py
    .venv/bin/python tools/build_art.py --force   # rebuild everything
    .venv/bin/python tools/build_art.py --only=sintel,series_caminandes  # rebuild these
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "app" / "static" / "art"
CACHE = ROOT / ".art-cache"
FONT = ROOT / "tools" / "fonts" / "PlusJakartaSans-Variable.woff2"
UA = {"User-Agent": "m3u-api-tester/1.0 (https://github.com/m3ue; hello@sparkison.dev)"}

POSTER_SIZE = (780, 1170)
BACKDROP_SIZE = (1920, 1080)

# Commons only renders these thumbnail widths; anything else is a 400.
_COMMONS_WIDTHS = (330, 500, 960, 1280, 1920, 3840)

# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------
# poster:   Commons file name or "tmdb:<file>", or None to compose one from the backdrop
# backdrop: (Commons video, second) for a frame grab, or a Commons still
# logo:     Commons file name or "tmdb:<file>" for a real title logo, None to
#           generate one, or False for none
#
# "tmdb:<file>" is an image hosted by The Movie Database (image.tmdb.org): the
# official posters and title logos of the Blender films, and the title
# wordmarks of the public-domain classics. Commons has almost no clearlogos.
# focus:    horizontal focus (0-1) when cropping a composed poster from the frame
# backdrop_vfocus: vertical focus (0-1) when the backdrop is cropped from a portrait image

TITLES: dict[str, dict] = {
    # Blender films
    "charge": {
        "title": "Charge",
        "poster": "Charge-movie poster.jpg",
        "backdrop": ("Charge - Blender Open Movie-full movie.webm", 92),
        "logo": "Charge-movie logo.png",
    },
    "sprite_fright": {
        "title": "Sprite Fright",
        "poster": "Sprite Fright-movie poster.png",
        "logo": "tmdb:eHUj6cIvrKH0bDIDnpOeYS1qCHY.png",
        # No video on Commons: crop the characters from above the poster title.
        "backdrop": "Sprite Fright-movie poster.png",
        "backdrop_vfocus": 0.33,
    },
    "coffee_run": {
        "title": "Coffee Run",
        "poster": "Coffee Run-movie poster.png",
        "backdrop": ("Coffee Run - Blender Open Movie-full movie.webm", 138),
        "logo": "tmdb:sx2vRPylsENMZtBPFsnKwziD3qm.png",
    },
    "spring": {
        "title": "Spring",
        "poster": "Spring2019PillarPosterBlender.jpg",
        "backdrop": ("Spring - Blender Open Movie.webm", 69),
        "logo": "tmdb:wL7MtOeHhOWbD9IghGlELEXpCUO.png",
    },
    "hero": {
        "title": "Hero",
        "poster": None,
        "backdrop": ("HERO - Blender Open Movie-full movie.webm", 60),
        "focus": 0.78,
    },
    "glass_half": {
        "title": "Glass Half",
        "poster": "tmdb:hrAEYBMb6vitzXMvBC7RKj3ZyWt.jpg",
        "backdrop": ("Glass Half - Blender Open Movie-full movie.webm", 28),
    },
    "cosmos_laundromat": {
        "title": "Cosmos Laundromat",
        "poster": "Cosmos Laundromat Victor Poster.jpg",
        "backdrop": (
            "Cosmos Laundromat - First Cycle - Official Blender Foundation release.webm",
            548,
        ),
        "logo": "tmdb:kJL8smUGlQ29mPLcook393vYt4X.png",
    },
    "tears_of_steel": {
        "title": "Tears of Steel",
        "poster": "Tos-poster.png",
        "backdrop": ("Tears of Steel 1080p.webm", 258),
        "logo": "tmdb:z189jjuLnQ77QyipJ0i33mGEjiS.png",
    },
    "sintel": {
        "title": "Sintel",
        "poster": "Sintel poster.jpg",
        "backdrop": ("Sintel movie 4K.webm", 133),
        "logo": "tmdb:p3NwyW8Jf5AGmKk5B0K69MhiMWv.png",
    },
    "big_buck_bunny": {
        "title": "Big Buck Bunny",
        "poster": "Big buck bunny poster big.jpg",
        "backdrop": ("Big Buck Bunny 4K.webm", 476),
        "logo": "tmdb:fW0heBZpksNXSNAeLl0wT2N7cD3.png",
    },
    "elephants_dream": {
        "title": "Elephants Dream",
        "poster": "Elephants Dream - Final Poster Source.png",
        "backdrop": "Elephants Dream s8 emocu.jpg",
        "logo": "tmdb:nwQ5ad5XgURpzx6SO50fs63T0A7.png",
    },
    # Public-domain classics
    "night_of_the_living_dead": {
        "title": "Night of the Living Dead",
        "poster": "Night Of The Living Dead (1968) - Poster.jpg",
        "backdrop": ("Night of the Living Dead (1968).webm", 3164),
        "logo": "tmdb:yF4kkREKLvfg50uBeWSvkebezzu.png",
    },
    "his_girl_friday": {
        "title": "His Girl Friday",
        "poster": "His Girl Friday (1940 poster).jpg",
        "backdrop": ("His Girl Friday (1940).webm", 4138),
        "logo": "tmdb:12Yew4WWOXPOWTkVIA7QVrvI5xe.png",
    },
    "the_general": {
        "title": "The General",
        "poster": "The General (1926) - Movie Poster 2.png",
        "backdrop": ("The General (1926).webm", 3414),
        "logo": "tmdb:3E1UqyUWi9t6EbmqRoOjZvApauu.png",
    },
    "nosferatu": {
        "title": "Nosferatu",
        "poster": None,
        "backdrop": "Nosferatu (1922) - Count Orlok Standing In A Wooden Doorway.png",
        "focus": 0.5,
        # The original 1922 wordmark (also on Commons as "Nosferatu logo.png").
        "logo": "tmdb:kTA3IdcJhxjCrshUFPTB0xo8feq.png",
    },
    # Caminandes episodes (stills only; the series gets a composed poster)
    "caminandes_1": {
        "title": "Llama Drama",
        "poster": None,
        "backdrop": "Pablo Vazquez - Caminandes - Episode 1 - Llama Drama - Cover thumbnail.png",
        "logo": False,
    },
    "caminandes_2": {
        "title": "Gran Dillama",
        "poster": None,
        "backdrop": "Blender Foundation - Caminandes - Episode 2 - Gran Dillama - Cover thumbnail.png",
        "logo": False,
    },
    "caminandes_3": {
        "title": "Llamigos",
        "poster": None,
        "backdrop": "Blender Foundation - Caminandes - Episode 3 - Llamigos - Cover thumbnail.png",
        "logo": False,
    },
}

# Series artwork: the backdrop is a film frame or another title's backdrop, the
# poster is real box art ("poster") or composed from the backdrop, and the logo
# is generated (none of these collections has one of its own).
SERIES: dict[str, dict] = {
    "series_caminandes": {
        "title": "Caminandes",
        # A clean frame: the episode cover thumbnails carry their own title text.
        "frame": ("Caminandes - Gran Dillama - Blender Foundation's new Open Movie.webm", 21),
        # The Llama Drama poster, titled for the series.
        "poster": "tmdb:66VPke0YSiyfe97aobbcZ55ts56.jpg",
    },
    "series_blender_open_movies": {
        "title": "Blender Open Movies",
        "from": "sintel",
        "focus": 0.55,
    },
    "series_blender_studio_shorts": {
        "title": "Blender Studio Shorts",
        "from": "spring",
        "focus": 0.5,
    },
}


# Cast photos: (source, centre x, centre y, side), all fractions of the source
# width. source is a Commons file, or "art:<key>" for an already-built
# backdrop. Classic-film actors use public-domain portraits and film stills;
# the Blender films use their characters as seen on screen, not photos of the
# (living) voice actors.
CAST: dict[str, tuple[str, float, float, float]] = {
    "cary_grant": ("Cary Grant, 1932.jpg", 0.55, 0.28, 0.5),
    "rosalind_russell": ("Rosalind Russell (1907-1976) portrait.jpg", 0.48, 0.36, 0.5),
    "ralph_bellamy": ("Ralph Bellamy by A. L. Whitey Schafer.jpg", 0.47, 0.3, 0.55),
    "buster_keaton": ('Buster Keaton in "The General" LCCN2014710087.jpg', 0.47, 0.3, 0.45),
    "marion_mack": ("Marion Mack - Nov 1921 EH.jpg", 0.3, 0.3, 0.55),
    "glen_cavender": ("Glen Cavender.jpg", 0.5, 0.28, 0.5),
    "max_schreck": (
        "Max Schreck as Count Orlok in Nosferatu \u2013 Eine Symphonie des Grauens (1922).jpg",
        0.47, 0.12, 0.35,
    ),
    "gustav_von_wangenheim": ("Gustav von Wangenheim 1922.jpg", 0.52, 0.27, 0.5),
    "alexander_granach": ("Alexander Granach by Eberth.jpg", 0.47, 0.38, 0.65),
    "duane_jones": ("Duane Jones NLD.jpg", 0.7, 0.38, 0.35),
    "judith_odea": ("Judith O'Dea clutching grave in Night of the Living Dead bw.jpg", 0.4, 0.4, 0.38),
    "karl_hardman": ("Karl Hardman as Harry Cooper in Night of the Living Dead.png", 0.48, 0.38, 0.38),
    "marilyn_eastman": ("Marilyn Eastman as Helen Cooper in Night of the Living Dead.png", 0.42, 0.25, 0.28),
    "bunny": ("art:big_buck_bunny", 0.5, 0.45, 0.45),
    "frank": ("Big.Buck.Bunny.-.Frank.Rinky.Gimera.png", 0.27, 0.45, 0.24),
    "rinky": ("Big.Buck.Bunny.-.Frank.Rinky.Gimera.png", 0.53, 0.32, 0.2),
    "gimera": ("Big.Buck.Bunny.-.Frank.Rinky.Gimera.png", 0.7, 0.58, 0.2),
    "koro": ("art:series_caminandes", 0.75, 0.25, 0.2),
    "oti": (
        "Blender Foundation - Caminandes - Episode 3 - Llamigos - Koro and Oti share more food to eat at night.png",
        0.57, 0.57, 0.15,
    ),
    "sintel": ("art:sintel", 0.47, 0.45, 0.4),
    "proog": ("Elephants Dream - Final Poster Source.png", 0.53, 0.22, 0.15),
    "emo": ("Elephants Dream - Final Poster Source.png", 0.4, 0.25, 0.15),
}
CAST_SIZE = 400


# ---------------------------------------------------------------------------
# Commons fetching
# ---------------------------------------------------------------------------


def _commons_thumb(file_name: str, width: int, seek: int | None = None) -> str:
    name = file_name.replace(" ", "_")
    digest = hashlib.md5(name.encode()).hexdigest()
    quoted = urllib.parse.quote(name)
    prefix = f"{width}px-" + (f"seek%3D{seek}-" if seek is not None else "")
    # Video thumbnails are rendered as JPEG; stills keep their own extension.
    suffix = ".jpg" if name.lower().endswith((".webm", ".ogv")) else ""
    return (
        "https://upload.wikimedia.org/wikipedia/commons/thumb/"
        f"{digest[0]}/{digest[:2]}/{quoted}/{prefix}{quoted}{suffix}"
    )


def _get(url: str) -> bytes:
    """GET with a cache and polite 429 backoff (Commons throttles render misses)."""
    CACHE.mkdir(exist_ok=True)
    cached = CACHE / hashlib.sha1(url.encode()).hexdigest()
    if cached.exists():
        return cached.read_bytes()
    for _ in range(10):
        try:
            request = urllib.request.Request(url, headers=UA)
            data = urllib.request.urlopen(request, timeout=180).read()
            cached.write_bytes(data)
            time.sleep(2)
            return data
        except urllib.error.HTTPError as error:
            if error.code != 429:
                raise
            wait = int(error.headers.get("retry-after") or 15) + 3
            print(f"  429, waiting {wait}s")
            time.sleep(wait)
    raise RuntimeError(f"gave up on {url}")


def _commons_image(file_name: str, min_width: int, seek: int | None = None) -> Image.Image:
    width = next((w for w in _COMMONS_WIDTHS if w >= min_width), _COMMONS_WIDTHS[-1])
    data = _get(_commons_thumb(file_name, width, seek))
    return Image.open(io.BytesIO(data)).convert("RGBA")


def _commons_scaled(file_name: str, width: int) -> Image.Image:
    """Up to `width` wide, never upscaled (the API caps the thumb at the original)."""
    query = urllib.parse.urlencode(
        {
            "action": "query",
            "titles": f"File:{file_name}",
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": width,
            "format": "json",
        }
    )
    info = _get(f"https://commons.wikimedia.org/w/api.php?{query}")
    page = next(iter(json.loads(info)["query"]["pages"].values()))
    url = page["imageinfo"][0].get("thumburl") or page["imageinfo"][0]["url"]
    return Image.open(io.BytesIO(_get(url))).convert("RGB")


def _tmdb_image(file_name: str) -> Image.Image:
    """An original-size image from The Movie Database's image CDN."""
    data = _get(f"https://image.tmdb.org/t/p/original/{file_name}")
    return Image.open(io.BytesIO(data)).convert("RGBA")


def _source_image(source: str, min_width: int) -> Image.Image:
    """A "tmdb:<file>" image, otherwise a Commons file."""
    if source.startswith("tmdb:"):
        return _tmdb_image(source.removeprefix("tmdb:"))
    return _commons_image(source, min_width)


def _cast_photo(source: str, cx: float, cy: float, side: float) -> Image.Image:
    if source.startswith("art:"):
        image = Image.open(OUT / source.removeprefix("art:") / "backdrop.jpg").convert("RGB")
    else:
        image = _commons_scaled(source, 1920)
    size = side * image.width
    left = min(max(cx * image.width - size / 2, 0), image.width - size)
    top = min(max(cy * image.height - size / 2, 0), max(image.height - size, 0))
    crop = image.crop((round(left), round(top), round(left + size), round(top + size)))
    return crop.resize((CAST_SIZE, CAST_SIZE), Image.LANCZOS)


# ---------------------------------------------------------------------------
# Image helpers
# ---------------------------------------------------------------------------


def _font(size: int, weight: bytes = b"ExtraBold") -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(FONT), size)
    font.set_variation_by_name(weight)
    return font


def _cover(
    image: Image.Image, size: tuple[int, int], focus: float = 0.5, vfocus: float = 0.5
) -> Image.Image:
    """Scale to fill `size`, cropping the overflow around a focus point."""
    target_w, target_h = size
    scale = max(target_w / image.width, target_h / image.height)
    resized = image.resize(
        (round(image.width * scale), round(image.height * scale)), Image.LANCZOS
    )
    left = round((resized.width - target_w) * focus)
    top = round((resized.height - target_h) * vfocus)
    return resized.crop((left, top, left + target_w, top + target_h))


def _wrap(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for word in text.split():
        candidate = f"{lines[-1]} {word}" if lines else word
        if lines and font.getlength(candidate) <= max_width:
            lines[-1] = candidate
        else:
            lines.append(word)
    return lines


def _compose_poster(backdrop: Image.Image, title: str, focus: float) -> Image.Image:
    """A 2:3 poster cropped from a frame, darkened at the base, titled."""
    poster = _cover(backdrop.convert("RGB"), POSTER_SIZE, focus)
    shade = Image.new("L", POSTER_SIZE, 0)
    shade_draw = ImageDraw.Draw(shade)
    start = int(POSTER_SIZE[1] * 0.5)
    for y in range(start, POSTER_SIZE[1]):
        alpha = int(235 * ((y - start) / (POSTER_SIZE[1] - start)) ** 1.4)
        shade_draw.line([(0, y), (POSTER_SIZE[0], y)], fill=alpha)
    poster.paste(Image.new("RGB", POSTER_SIZE, (8, 8, 14)), (0, 0), shade)

    draw = ImageDraw.Draw(poster)
    margin = 56
    size = 116
    font = _font(size)
    lines = _wrap(title.upper(), font, POSTER_SIZE[0] - margin * 2)
    while len(lines) > 3 or any(font.getlength(line) > POSTER_SIZE[0] - margin * 2 for line in lines):
        size -= 6
        font = _font(size)
        lines = _wrap(title.upper(), font, POSTER_SIZE[0] - margin * 2)
    line_height = int(size * 1.02)
    y = POSTER_SIZE[1] - margin - line_height * len(lines)
    for line in lines:
        width = font.getlength(line)
        draw.text(((POSTER_SIZE[0] - width) / 2, y), line, font=font, fill=(255, 255, 255))
        y += line_height
    return poster


def _generate_logo(title: str) -> Image.Image:
    """A transparent white title wordmark with a soft shadow (clearlogo)."""
    font = _font(150)
    lines = _wrap(title, font, 1300)
    line_height = 160
    width = int(max(font.getlength(line) for line in lines)) + 40
    height = line_height * len(lines) + 40
    text = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(text)
    for index, line in enumerate(lines):
        draw.text((20, 10 + index * line_height), line, font=font, fill=255)
    shadow = text.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.55))
    logo = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    logo.paste((0, 0, 0, 255), (4, 6), shadow)
    logo.paste((255, 255, 255, 255), (0, 0), text)
    return logo.crop(logo.getbbox())


def _save_logo(logo: Image.Image, path: Path) -> None:
    """Trim to the visible pixels and cap at 900x360."""
    logo = logo.convert("RGBA")
    bbox = logo.getchannel("A").getbbox()
    if bbox:
        logo = logo.crop(bbox)
    logo.thumbnail((900, 360), Image.LANCZOS)
    path.parent.mkdir(parents=True, exist_ok=True)
    logo.save(path, optimize=True)


def _save_jpeg(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(path, "JPEG", quality=86, optimize=True, progressive=True)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def build(force: bool = False, only: set[str] | None = None) -> None:
    """Build missing art; `force` rebuilds it, limited to `only` keys when given."""
    backdrops: dict[str, Image.Image] = {}

    def stale(key: str, path: Path) -> bool:
        if only is not None and key not in only:
            return not path.exists()
        return force or not path.exists()

    for key, spec in TITLES.items():
        folder = OUT / key
        print(key)
        source = spec["backdrop"]
        if isinstance(source, tuple):
            frame = _commons_image(source[0], BACKDROP_SIZE[0], seek=source[1])
        else:
            frame = _commons_image(source, BACKDROP_SIZE[0])
        backdrop = _cover(
            frame.convert("RGB"), BACKDROP_SIZE, vfocus=spec.get("backdrop_vfocus", 0.5)
        )
        backdrops[key] = backdrop
        if stale(key, folder / "backdrop.jpg"):
            _save_jpeg(backdrop, folder / "backdrop.jpg")

        if spec.get("poster") is not None or not key.startswith("caminandes_"):
            if stale(key, folder / "poster.jpg"):
                if spec.get("poster"):
                    source_poster = _source_image(spec["poster"], 960)
                    poster = _cover(source_poster.convert("RGB"), POSTER_SIZE)
                else:
                    poster = _compose_poster(backdrop, spec["title"], spec.get("focus", 0.5))
                _save_jpeg(poster, folder / "poster.jpg")

        logo_spec = spec.get("logo")
        if logo_spec is not False and stale(key, folder / "logo.png"):
            if logo_spec:
                logo = _source_image(logo_spec, 960)
            else:
                logo = _generate_logo(spec["title"])
            _save_logo(logo, folder / "logo.png")

    for key, spec in SERIES.items():
        folder = OUT / key
        print(key)
        if "frame" in spec:
            video, seek = spec["frame"]
            frame = _commons_image(video, BACKDROP_SIZE[0], seek=seek)
            backdrop = _cover(frame.convert("RGB"), BACKDROP_SIZE)
        else:
            backdrop = backdrops[spec["from"]]
        if stale(key, folder / "backdrop.jpg"):
            _save_jpeg(backdrop, folder / "backdrop.jpg")
        if stale(key, folder / "poster.jpg"):
            if spec.get("poster"):
                poster = _cover(_source_image(spec["poster"], 960).convert("RGB"), POSTER_SIZE)
            else:
                poster = _compose_poster(backdrop, spec["title"], spec["focus"])
            _save_jpeg(poster, folder / "poster.jpg")
        if stale(key, folder / "logo.png"):
            _save_logo(_generate_logo(spec["title"]), folder / "logo.png")

    for slug, (source, cx, cy, side) in CAST.items():
        path = OUT / "cast" / f"{slug}.jpg"
        if stale(f"cast/{slug}", path):
            print(f"cast/{slug}")
            _save_jpeg(_cast_photo(source, cx, cy, side), path)


if __name__ == "__main__":
    _only = next((arg.split("=", 1)[1] for arg in sys.argv if arg.startswith("--only=")), None)
    build(
        force="--force" in sys.argv or _only is not None,
        only=set(_only.split(",")) if _only else None,
    )
