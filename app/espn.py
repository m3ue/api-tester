"""
Parity ESPN: a deterministic stand-in for the ESPN site API endpoints m3u-editor's Sports
screen and sports AED profiles read (scoreboards, team lists and game summaries).

The editor's `sports_espn_api_url` setting points at `/espn` here. Every answer is fixed:
the NFL and the Premier League have games around 2026-12-01 (the parity suites' pinned day),
one finished, one under way and one to come, with broadcasts, a venue and season windows;
every other league and day is an empty, in-season scoreboard. Cricket has no team lists (a
404, as ESPN answers).
"""

from __future__ import annotations

SEASON = {
    "calendarStartDate": "2026-08-01T07:00Z",
    "calendarEndDate": "2027-02-15T07:59Z",
}

TEAMS = {
    "football/nfl": [
        {
            "id": "12",
            "displayName": "Kansas City Chiefs",
            "shortDisplayName": "Chiefs",
            "name": "Chiefs",
            "abbreviation": "KC",
            "location": "Kansas City",
            "color": "#E31837",
            "alternateColor": "FFB612",
            "logo": "https://a.espncdn.test/kc.png",
        },
        {
            "id": "7",
            "displayName": "Denver Broncos",
            "shortDisplayName": "Broncos",
            "name": "Broncos",
            "abbreviation": "DEN",
            "location": "Denver",
            "color": "fb4f14",
            "logos": [{"href": "https://a.espncdn.test/den.png"}],
        },
        {
            "id": "13",
            "displayName": "Las Vegas Raiders",
            "shortDisplayName": "Raiders",
            "name": "Raiders",
            "abbreviation": "LV",
            "location": "Las Vegas",
        },
        {
            "id": "24",
            "displayName": "los Angeles Chargers",
            "shortDisplayName": "Chargers",
            "name": "Chargers",
            "abbreviation": "LAC",
            "location": "Los Angeles",
        },
    ],
    "soccer/eng.1": [
        {
            "id": "359",
            "displayName": "Arsenal",
            "shortDisplayName": "Arsenal",
            "name": "Arsenal",
            "abbreviation": "ARS",
            "location": "Arsenal",
            "color": "ef0107",
        },
        {
            "id": "363",
            "displayName": "Chelsea",
            "shortDisplayName": "Chelsea",
            "name": "Chelsea",
            "abbreviation": "CHE",
            "location": "Chelsea",
            "color": "034694",
        },
        {
            "id": "360",
            "displayName": "Manchester United",
            "shortDisplayName": "Man United",
            "name": "Manchester United",
            "abbreviation": "MUN",
            "location": "Manchester United",
        },
    ],
}


def _team(league: str, team_id: str) -> dict:
    return next(team for team in TEAMS[league] if team["id"] == team_id)


def _event(
    league: str,
    event_id: str,
    date: str,
    home: str,
    away: str,
    state: str,
    scores: tuple[str, str] | None,
) -> dict:
    detail = {
        "pre": "Sun, December 1st at 2:00 PM MST",
        "in": "Q3 4:12",
        "post": "Final",
    }[state]
    competitors = []
    for side, team_id, score in (
        ("home", home, scores[0] if scores else None),
        ("away", away, scores[1] if scores else None),
    ):
        competitor = {"homeAway": side, "team": _team(league, team_id)}
        if score is not None:
            competitor["score"] = score
            competitor["winner"] = state == "post" and score == max(scores, key=int)
        competitors.append(competitor)
    return {
        "id": event_id,
        "uid": f"s:{'20' if league.startswith('football') else '600'}~l:{'28' if league.startswith('football') else '700'}~e:{event_id}",
        "date": date,
        "name": f"{_team(league, away)['displayName']} at {_team(league, home)['displayName']}",
        "status": {
            "type": {
                "state": state,
                "shortDetail": detail,
                "name": f"STATUS_{state.upper()}",
            }
        },
        "competitions": [
            {
                "venue": {"fullName": f"{_team(league, home)['displayName']} Stadium"},
                "broadcasts": [{"names": ["CBS", "Paramount+"]}, {"names": ["CBS"]}],
                "competitors": competitors,
            }
        ],
    }


GAMES = {
    ("football/nfl", "20261130"): [
        _event(
            "football/nfl", "401", "2026-11-30T18:00Z", "12", "13", "post", ("27", "20")
        )
    ],
    ("football/nfl", "20261201"): [
        _event("football/nfl", "402", "2026-12-01T21:00Z", "12", "7", "pre", None),
        _event(
            "football/nfl", "403", "2026-12-01T13:30Z", "24", "13", "in", ("10", "7")
        ),
    ],
    ("football/nfl", "20261202"): [
        _event("football/nfl", "404", "2026-12-02T01:15Z", "7", "24", "pre", None)
    ],
    ("soccer/eng.1", "20261201"): [
        _event("soccer/eng.1", "700", "2026-12-01T20:00Z", "359", "363", "pre", None)
    ],
    ("soccer/eng.1", "20261203"): [
        _event("soccer/eng.1", "701", "2026-12-03T19:45Z", "360", "359", "pre", None)
    ],
}


def scoreboard(sport: str, slug: str, query: dict[str, str]) -> tuple[int, dict]:
    league = f"{sport}/{slug}"
    return 200, {
        "leagues": [
            {
                **SEASON,
                "logos": [
                    {"href": f"https://a.espncdn.test/{slug}.png", "rel": ["full"]},
                    {
                        "href": f"https://a.espncdn.test/{slug}-dark.png",
                        "rel": ["full", "dark"],
                    },
                ],
            }
        ],
        "events": GAMES.get((league, query.get("dates", "")), []),
    }


def teams(sport: str, slug: str) -> tuple[int, dict]:
    if sport == "cricket":
        return 404, {"message": "Not found"}
    league = f"{sport}/{slug}"
    return 200, {
        "sports": [
            {"leagues": [{"teams": [{"team": team} for team in TEAMS.get(league, [])]}]}
        ]
    }


def summary(sport: str, slug: str, event_id: str) -> tuple[int, dict]:
    league = f"{sport}/{slug}"
    event = next(
        (
            event
            for (key, _), games in GAMES.items()
            if key == league
            for event in games
            if event["id"] == event_id
        ),
        None,
    )
    if event is None:
        return 404, {"message": "Not found"}
    competition = event["competitions"][0]
    header_competitors = [
        {
            **competitor,
            "linescores": [{"displayValue": "7"}, {"value": 3}, "x"]
            if competitor["homeAway"] == "home"
            else [{"displayValue": "0"}],
            "record": [
                {"type": "home", "summary": "5-1"},
                {"type": "total", "summary": "9-3"},
            ],
        }
        for competitor in competition["competitors"]
    ]
    home_id = header_competitors[0]["team"]["id"]
    return 200, {
        "header": {
            "id": event["id"],
            "competitions": [
                {
                    **competition,
                    "date": event["date"],
                    "competitors": header_competitors,
                }
            ],
            "status": event["status"],
            "name": event["name"],
        },
        "format": {"regulation": {"periods": 2, "slug": "quarter"}},
        "keyEvents": [
            {
                "scoringPlay": True,
                "text": "Touchdown",
                "clock": {"displayValue": "12'"},
                "team": {"id": home_id},
                "homeScore": 7,
                "awayScore": 0,
            },
            {
                "scoringPlay": False,
                "type": {"type": "yellow-card"},
                "shortText": "Booked",
                "period": {"number": 2},
                "clock": {"displayValue": "4:12"},
            },
            {"scoringPlay": False, "type": {"type": "kickoff"}, "text": "Kick off"},
        ],
        "boxscore": {
            "teams": [
                {
                    "homeAway": "home",
                    "statistics": [
                        {
                            "name": "totalYards",
                            "label": "TOTAL YARDS",
                            "displayValue": "312",
                        },
                        {
                            "name": "batting",
                            "stats": [
                                {
                                    "name": "hits",
                                    "displayName": "Hits",
                                    "displayValue": "9",
                                }
                            ],
                        },
                    ],
                },
                {
                    "homeAway": "away",
                    "statistics": [
                        {
                            "name": "totalYards",
                            "label": "TOTAL YARDS",
                            "displayValue": "280",
                        }
                    ],
                },
            ]
        },
        "leaders": [
            {
                "team": {"id": home_id},
                "leaders": [
                    {
                        "name": "passingYards",
                        "displayName": "Passing Yards",
                        "leaders": [
                            {
                                "displayValue": "250 YDS",
                                "athlete": {
                                    "displayName": "Q. Back",
                                    "headshot": {
                                        "href": "https://a.espncdn.test/qb.png"
                                    },
                                },
                            }
                        ],
                    }
                ],
            }
        ],
        "gameInfo": {
            "venue": {
                "fullName": "Stadium",
                "address": {"city": "Kansas City", "state": "MO"},
            },
            "attendance": "73000",
            "officials": [{"displayName": "Ref One"}, "nobody"],
        },
        "seasonseries": [{"summary": None}, {"summary": "Series tied 1-1"}],
    }


def respond(path: str, query: dict[str, str]) -> tuple[int, dict]:
    """ESPN's status and JSON answer to one site API request (`{sport}/{slug}/{endpoint}`)."""
    parts = path.strip("/").split("/")
    if len(parts) != 3:
        return 404, {"message": "Not found"}
    sport, slug, endpoint = parts
    if endpoint == "scoreboard":
        return scoreboard(sport, slug, query)
    if endpoint == "teams":
        return teams(sport, slug)
    if endpoint == "summary":
        return summary(sport, slug, query.get("event", ""))
    return 404, {"message": "Not found"}
