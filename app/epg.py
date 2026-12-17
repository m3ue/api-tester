"""
Dynamic EPG (Electronic Programme Guide) generator.

Programmes are generated on the fly from a looping schedule per channel, so
the guide is always populated for any date. Each schedule entry has its own
length (a 30-minute bulletin, a 2-hour feature), and the loop is anchored to a
fixed epoch so every request agrees on what is on when.

The film channels (Open Movie Channel, Classic Cinema, Kids Zone) schedule
titles from the VOD catalog and carry their artwork, category, year and
episode numbers, which m3u-editor sends for `details=1` and the app shows in
the guide preview.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache

from app.data import FILMS, art, release_year

_EPOCH = datetime(2024, 1, 1, tzinfo=timezone.utc)

# ---------------------------------------------------------------------------
# Programme builders
# ---------------------------------------------------------------------------


def _show(title: str, description: str, minutes: int, category: str, **extra) -> dict:
    return {
        "title": title,
        "description": description,
        "minutes": minutes,
        "category": category,
        **extra,
    }


def _film(key: str, minutes: int, category: str = "Movie") -> dict:
    film = FILMS[key]
    return _show(
        film["name"],
        film["plot"],
        minutes,
        category,
        year=release_year(film["released"]),
        rating=film["age"] if film["age"] != "NR" else "",
        poster_url=art(key, "poster.jpg"),
        backdrop_url=art(key, "backdrop.jpg"),
        icon=art(key, "backdrop.jpg"),
    )


def _caminandes(number: int, title: str, description: str) -> dict:
    key = f"caminandes_{number}"
    return _show(
        "Caminandes",
        description,
        15,
        "Kids",
        subtitle=title,
        season=1,
        episode=number,
        poster_url=art("series_caminandes", "poster.jpg"),
        backdrop_url=art(key, "backdrop.jpg"),
        icon=art(key, "backdrop.jpg"),
    )


# ---------------------------------------------------------------------------
# Schedules (one loop per channel; lengths in minutes)
# ---------------------------------------------------------------------------

_NEWS = [
    _show(
        "Morning Briefing",
        "The day's top stories and breaking news.",
        60,
        "News",
        is_new=1,
    ),
    _show("Market Watch", "Live financial news and market analysis.", 30, "News"),
    _show(
        "World Update", "International headlines from our correspondents.", 30, "News"
    ),
    _show(
        "Weather & Traffic",
        "Regional weather forecasts and traffic updates.",
        30,
        "News",
    ),
    _show("Tech Report", "The latest in technology and innovation.", 30, "News"),
    _show(
        "Political Roundup", "Analysis of today's political developments.", 60, "News"
    ),
    _show("Health & Wellness", "Tips and news on healthy living.", 30, "News"),
    _show("Science Today", "Breaking science and research stories.", 30, "News"),
    _show(
        "Evening Edition", "A full recap of today's top stories.", 60, "News", is_new=1
    ),
    _show("Night Watch", "Overnight news and analysis.", 90, "News"),
]

_BUSINESS = [
    _show(
        "Opening Bell", "Live coverage of the market open.", 60, "Business", is_new=1
    ),
    _show("Market Watch", "Live financial news and market analysis.", 30, "Business"),
    _show(
        "Small Business Hour",
        "Founders and owners on what is working now.",
        60,
        "Business",
    ),
    _show("The Close", "How the markets finished the day.", 60, "Business", is_new=1),
    _show("Money Matters", "Personal finance questions answered.", 30, "Business"),
    _show(
        "Global Trade", "Shipping, supply chains and the world economy.", 30, "Business"
    ),
]

_SPORTS = [
    _show(
        "Game Day Preview", "Preview of today's major sporting events.", 30, "Sports"
    ),
    _show(
        "Live Match Coverage",
        "Live commentary from the stadium.",
        120,
        "Sports",
        is_new=1,
        premiere=1,
    ),
    _show(
        "Highlights Reel", "Best plays and moments from recent matches.", 30, "Sports"
    ),
    _show(
        "Post-Match Analysis", "In-depth analysis of the day's fixtures.", 60, "Sports"
    ),
    _show(
        "Transfer Talk", "Latest transfer rumours and confirmed signings.", 30, "Sports"
    ),
    _show(
        "Legends of the Game",
        "Profiles of sporting icons.",
        60,
        "Sports",
        previously_shown=1,
    ),
    _show(
        "Training Ground",
        "Behind-the-scenes access to professional training.",
        30,
        "Sports",
    ),
    _show("Stats Deep Dive", "Advanced statistics and data insights.", 30, "Sports"),
]

_ENTERTAINMENT = [
    _show(
        "Morning Show",
        "Celebrity interviews and entertainment news.",
        90,
        "Entertainment",
        is_new=1,
    ),
    _show("Talk Time", "Topical discussions with special guests.", 60, "Talk"),
    _show("Movie Review", "Critics rate the week's new releases.", 30, "Entertainment"),
    _show("Music Hour", "New music videos and artist profiles.", 60, "Music"),
    _show(
        "Comedy Corner",
        "Stand-up highlights and funny clips.",
        30,
        "Comedy",
        previously_shown=1,
    ),
    _show("Drama Spotlight", "Previews and recaps of top drama series.", 30, "Drama"),
    _show(
        "Late Night Live", "Live entertainment and interviews.", 60, "Talk", is_new=1
    ),
    _show("Chart Show", "This week's top 20 music countdown.", 60, "Music"),
]

_OPEN_MOVIES = [
    _film("charge", 15),
    _film("sprite_fright", 15),
    _film("coffee_run", 15),
    _film("spring", 15),
    _film("hero", 15),
    _film("glass_half", 15),
    _film("cosmos_laundromat", 15),
    _film("tears_of_steel", 15),
    _film("sintel", 30),
    _film("big_buck_bunny", 15),
    _film("elephants_dream", 15),
    _show(
        "Behind the Open Movies",
        "How a small studio makes films with free and open-source software.",
        30,
        "Documentary",
    ),
]

_CLASSICS = [
    _film("night_of_the_living_dead", 120),
    _film("his_girl_friday", 120),
    _film("the_general", 90),
    _film("nosferatu", 120),
    _show(
        "Silver Screen Stories",
        "The making of the classics, from the studio archives.",
        30,
        "Documentary",
    ),
]

_KIDS = [
    _caminandes(
        1,
        "Llama Drama",
        "Koro the llama wants to get to the other side of the road. The road has other ideas.",
    ),
    _caminandes(
        2,
        "Gran Dillama",
        "Koro spots fresh green grass on the far side of a fence, and nothing will keep him from it.",
    ),
    _caminandes(
        3,
        "Llamigos",
        "In wintry Patagonia, Koro meets Oti, a pesky penguin between him and a juicy red berry.",
    ),
    _film("big_buck_bunny", 15, "Kids"),
    _film("spring", 15, "Kids"),
    _show("Cartoon Parade", "A selection of fun animated shorts.", 30, "Kids"),
    _show(
        "Science Explorers",
        "Fun experiments kids can try at home.",
        30,
        "Kids",
        is_new=1,
    ),
    _show("Story Time", "Animated stories read by friendly voices.", 30, "Kids"),
    _film("coffee_run", 15, "Kids"),
    _show(
        "Animal Adventures", "Exciting wildlife documentaries for children.", 30, "Kids"
    ),
]

_DOCUMENTARY = [
    _show(
        "Planet Earth",
        "Exploring the world's most remote ecosystems.",
        60,
        "Documentary",
        season=2,
        episode=4,
    ),
    _show(
        "Space Odyssey",
        "The latest discoveries from space exploration.",
        60,
        "Documentary",
        is_new=1,
    ),
    _show(
        "The Deep",
        "Life in the ocean's darkest depths.",
        60,
        "Documentary",
        season=1,
        episode=6,
    ),
    _show(
        "Ancient Worlds",
        "Archaeological discoveries reshaping history.",
        60,
        "Documentary",
    ),
    _show(
        "Wild Encounters",
        "Close-up wildlife encounters in the field.",
        30,
        "Documentary",
    ),
    _show(
        "Future Cities", "How technology is transforming urban life.", 30, "Documentary"
    ),
]

_EPG_SCHEDULES: dict[str, list[dict]] = {
    "demo.news.24": _NEWS,
    "demo.world.report": _NEWS[3:] + _NEWS[:3],
    "demo.business.today": _BUSINESS,
    "demo.sports.hd": _SPORTS,
    "demo.sports.extra": _SPORTS[4:] + _SPORTS[:4],
    "demo.entertainment.1": _ENTERTAINMENT,
    "demo.entertainment.2": _ENTERTAINMENT[4:] + _ENTERTAINMENT[:4],
    "demo.movies.more": _OPEN_MOVIES,
    "demo.classic.cinema": _CLASSICS,
    "demo.kids.zone": _KIDS,
    "demo.nature.science": _DOCUMENTARY,
}

# Fields the editor only sends with details=1.
_DETAIL_KEYS = (
    "poster_url",
    "backdrop_url",
    "icon",
    "category",
    "rating",
    "season",
    "episode",
    "is_new",
    "premiere",
    "previously_shown",
    "year",
    "subtitle",
)


# ---------------------------------------------------------------------------
# Timeline
# ---------------------------------------------------------------------------


@lru_cache(maxsize=32)
def _loop(epg_channel_id: str) -> tuple[int, tuple[int, ...]]:
    """(loop length, start offset of each entry) in minutes."""
    schedule = _EPG_SCHEDULES[epg_channel_id]
    offsets, total = [], 0
    for entry in schedule:
        offsets.append(total)
        total += entry["minutes"]
    return total, tuple(offsets)


def _programmes_between(epg_channel_id: str, start: datetime, end: datetime):
    """Yield (loop index, entry index, start, end) for programmes overlapping [start, end)."""
    schedule = _EPG_SCHEDULES.get(epg_channel_id)
    if not schedule:
        return
    total, offsets = _loop(epg_channel_id)
    minutes = int((start - _EPOCH).total_seconds() // 60)
    loop_index = minutes // total
    while True:
        loop_start = _EPOCH + timedelta(minutes=loop_index * total)
        for index, entry in enumerate(schedule):
            programme_start = loop_start + timedelta(minutes=offsets[index])
            programme_end = programme_start + timedelta(minutes=entry["minutes"])
            if programme_start >= end:
                return
            if programme_end > start:
                yield loop_index, index, programme_start, programme_end
        loop_index += 1


def _listing(epg_channel_id: str, item: tuple, now: datetime, details: bool) -> dict:
    loop_index, index, start, end = item
    entry = _EPG_SCHEDULES[epg_channel_id][index]
    listing = {
        "id": f"{loop_index}-{index}",
        "epg_id": "1",
        "title": entry["title"],
        "lang": "en",
        "start": start.strftime("%Y-%m-%d %H:%M:%S"),
        "end": end.strftime("%Y-%m-%d %H:%M:%S"),
        "description": entry["description"],
        "channel_id": epg_channel_id,
        "start_timestamp": str(int(start.timestamp())),
        "stop_timestamp": str(int(end.timestamp())),
        "now_playing": 1 if start <= now < end else 0,
        "has_archive": 0,
    }
    if details:
        listing.update({key: entry[key] for key in _DETAIL_KEYS if entry.get(key)})
    return listing


def get_short_epg(
    epg_channel_id: str, now: datetime, limit: int = 4, details: bool = False
) -> list[dict]:
    """`limit` listings starting with the one on now."""
    items = _programmes_between(epg_channel_id, now, now + timedelta(days=7))
    listings = []
    for item in items:
        if len(listings) >= limit:
            break
        listings.append(_listing(epg_channel_id, item, now, details))
    return listings


def get_day_epg(
    epg_channel_id: str, day: datetime, now: datetime, details: bool = False
) -> list[dict]:
    """Listings overlapping one UTC day (how m3u-editor's get_epg_batch pages by `date`)."""
    start = day.replace(hour=0, minute=0, second=0, microsecond=0)
    items = _programmes_between(epg_channel_id, start, start + timedelta(days=1))
    return [_listing(epg_channel_id, item, now, details) for item in items]


def get_full_epg(epg_channel_id: str, now: datetime) -> list[dict]:
    """Four days back and four forward (get_simple_data_table)."""
    start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=4)
    items = _programmes_between(epg_channel_id, start, start + timedelta(days=8))
    return [_listing(epg_channel_id, item, now, False) for item in items]


# ---------------------------------------------------------------------------
# XMLTV (xmltv.php)
# ---------------------------------------------------------------------------


def _xmltv_time(moment: datetime) -> str:
    return moment.strftime("%Y%m%d%H%M%S +0000")


def get_xmltv(
    channels: list[dict], now: datetime, days_back: int = 1, days_forward: int = 3
) -> str:
    """The whole guide as XMLTV, as an Xtream provider's `xmltv.php` serves it: a `<channel>`
    per live stream (its `epg_channel_id`, which the M3U's `tvg-id` matches) and its
    programmes from `days_back` days before today (UTC) to `days_forward` days after.
    """
    from xml.sax.saxutils import escape, quoteattr

    start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
        days=days_back
    )
    end = start + timedelta(days=days_back + days_forward + 1)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<!DOCTYPE tv SYSTEM "xmltv.dtd">',
        '<tv generator-info-name="m3u-api-tester">',
    ]
    guided = [
        channel
        for channel in channels
        if channel.get("epg_channel_id") in _EPG_SCHEDULES
    ]
    for channel in guided:
        lines.append(f"  <channel id={quoteattr(channel['epg_channel_id'])}>")
        lines.append(f"    <display-name>{escape(channel['name'])}</display-name>")
        if channel.get("stream_icon"):
            lines.append(f"    <icon src={quoteattr(channel['stream_icon'])} />")
        lines.append("  </channel>")
    for channel in guided:
        epg_channel_id = channel["epg_channel_id"]
        schedule = _EPG_SCHEDULES[epg_channel_id]
        for _, index, programme_start, programme_end in _programmes_between(
            epg_channel_id, start, end
        ):
            entry = schedule[index]
            lines.append(
                f'  <programme start="{_xmltv_time(programme_start)}" '
                f'stop="{_xmltv_time(programme_end)}" channel={quoteattr(epg_channel_id)}>'
            )
            lines.append(f'    <title lang="en">{escape(entry["title"])}</title>')
            if entry.get("subtitle"):
                lines.append(
                    f'    <sub-title lang="en">{escape(entry["subtitle"])}</sub-title>'
                )
            lines.append(f'    <desc lang="en">{escape(entry["description"])}</desc>')
            if entry.get("year"):
                lines.append(f"    <date>{entry['year']}</date>")
            if entry.get("category"):
                lines.append(
                    f'    <category lang="en">{escape(entry["category"])}</category>'
                )
            if entry.get("icon"):
                lines.append(f"    <icon src={quoteattr(entry['icon'])} />")
            if entry.get("season") and entry.get("episode"):
                season, episode = entry["season"], entry["episode"]
                lines.append(
                    f'    <episode-num system="xmltv_ns">{season - 1}.{episode - 1}.</episode-num>'
                )
                lines.append(
                    f'    <episode-num system="onscreen">S{season:02d}E{episode:02d}</episode-num>'
                )
            if entry.get("rating"):
                lines.append(
                    f"    <rating><value>{escape(str(entry['rating']))}</value></rating>"
                )
            lines.append("  </programme>")
    lines.append("</tv>")
    return "\n".join(lines) + "\n"
