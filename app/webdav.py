"""
Parity WebDAV server: a deterministic media tree for backend testing.

m3u-editor's WebDAV library sync (``SyncMediaServer`` with ``WebDavMediaService``) is checked
against its Rust worker port by syncing the same tree into two database copies and comparing
every row. This module answers ``PROPFIND`` (``Depth: 1``) listings and file ``GET``s for the
tree's top folders (``TOP_FOLDERS``) at the server root. Basic auth names the scenario: user
``parity``, the password ``base`` or ``changed`` (a sync later: removed, renamed and added
files and folders).

The same tree, as ``{path, size}`` entries, is what the local media parity library writes to
disk (``files()``). It carries what the file name parsing must handle: years in parentheses,
dotted release names, no year, unicode and literal ``+`` in names, non-video files, season
and flat series folders, episodes without numbers, a ``both`` folder of movies and episodes,
and a torrent-named tree: single-episode folders (with an NFO title), season packs (one
holding an episode folder), a pack whose title prefixes a show's, a multi-season pack, a movie
folder, a folder with a garbled title and shows named two ways.
"""

from __future__ import annotations

import html
import zlib
from urllib.parse import quote

USERNAME = "parity"
SCENARIOS = ("base", "changed")
TOP_FOLDERS = ("Movies", "TV", "Mixed", "Torrent", "TorrentMovies")

_BASE_TREE = [
    "Movies/The Film (2019).mkv",
    "Movies/Another.Movie.2018.1080p.BluRay.mkv",
    "Movies/Plain Movie.mp4",
    "Movies/Space Movie 2001.avi",
    "Movies/Café ünïcode (2020).mkv",
    "Movies/Name+With+Plus (2015).mkv",
    "Movies/notes.txt",
    "Movies/Collection/Inner Film (2010).mkv",
    "Movies/Show.S01.1080p/Show.S01E01.mkv",
    "Movies/Extras/sample.MKV",
    "TV/Show One (2019)/Season 1/Show One S01E01 - Pilot.mkv",
    "TV/Show One (2019)/Season 1/Show One S01E02.mkv",
    "TV/Show One (2019)/Season 2/S02E01 - Return.mkv",
    "TV/Second.Show/S01E01.mkv",
    "TV/Second.Show/S01E02 - Two.mkv",
    "TV/Third Show/Season 03/03 - Numbered.mkv",
    "TV/Third Show/Season 03/Extras.mkv",
    "TV/Empty Show/readme.txt",
    "TV/loose.mkv",
    "Mixed/Movie In Both (2012).mkv",
    "Mixed/Show In Both S01E01.mkv",
    "Torrent/Euphoria.US.S01E01.1080p.WEB-DL/Euphoria.US.S01E01.1080p.WEB-DL.mkv",
    "Torrent/Euphoria.US.S01E01.1080p.WEB-DL/info.nfo",
    "Torrent/Euphoria.US.S01E02.1080p.WEB-DL/Euphoria.US.S01E02.1080p.WEB-DL.mkv",
    "Torrent/Euphoria.US.S01E02.1080p.WEB-DL/sample.mkv",
    "Torrent/Euphoria S02 1080p/Euphoria.S02E01.mkv",
    "Torrent/Euphoria S02 1080p/Euphoria.S02E02.mkv",
    "Torrent/Euphoria S02 1080p/Euphoria.S02E03.1080p/Euphoria.S02E03.1080p.mkv",
    "Torrent/Great Show S01 720p/Great.Show.S01E01.mkv",
    "Torrent/Great Show S01 720p/Great.Show.S01E02.mkv",
    "Torrent/Great.Show.2020.S02.1080p/Great.Show.S02E01.mkv",
    "Torrent/Other Show [S01-S02] 1080p/Season 1/Other.Show.S01E01.mkv",
    "Torrent/Other Show [S01-S02] 1080p/Season 2/Other.Show.S02E01.mkv",
    "Torrent/Some.Movie.2019.1080p.BluRay/Some.Movie.2019.1080p.BluRay.mkv",
    "Torrent/Plain Show Folder/Season 1/Plain.Show.S01E01.mkv",
    "Torrent/??? ???? S01E01/file.mkv",
    "Torrent/Mandy's Show & Co S01E01/Mandys.Show.S01E01.mkv",
    "Torrent/Mandys Show and Co S01E02/Mandys.Show.S01E02.mkv",
    "TorrentMovies/Big.Movie.2020.2160p.UHD.BluRay.mkv",
    "TorrentMovies/Show.Name.S01E01.mkv",
    "TorrentMovies/Pack.Show.S01.1080p/Pack.Show.S01E01.mkv",
    "TorrentMovies/[SITE.ORG] Old Film 1999 DVDRip.avi",
    "TorrentMovies/Movie Folder 2005/Movie Folder 2005 1080p.mkv",
]

_CHANGED_REMOVED = {
    "Movies/Plain Movie.mp4",
    "TV/Second.Show/S01E02 - Two.mkv",
    "Torrent/Great Show S01 720p/Great.Show.S01E02.mkv",
    "TorrentMovies/Show.Name.S01E01.mkv",
}

_CHANGED_ADDED = [
    "Movies/Brand New (2024).mkv",
    "TV/Show One (2019)/Season 2/S02E02 - More.mkv",
    "TV/New Series/Season 1/New Series S01E01.mkv",
    "Torrent/Euphoria.US.S02E04.1080p/Euphoria.US.S02E04.1080p.mkv",
    "TorrentMovies/Fresh.Film.2023.1080p.mkv",
]

_NFO = "Title           : The Beginning\r\nRuntime         : 58 min\r\n"


def files(scenario: str) -> list[dict]:
    """Every file of the scenario's tree: its path (under the root) and size."""
    paths = [
        path
        for path in _BASE_TREE
        if not (scenario == "changed" and path in _CHANGED_REMOVED)
    ]
    if scenario == "changed":
        paths += _CHANGED_ADDED
    return [
        {"path": path, "size": 1000 + zlib.crc32(path.encode()) % 50000}
        for path in paths
    ]


def content(scenario: str, path: str) -> bytes | None:
    """A file's bytes (NFO files carry a title; video files are their size in zeroes)."""
    for file in files(scenario):
        if file["path"] == path:
            return _NFO.encode() if path.endswith(".nfo") else b"\0" * file["size"]
    return None


def is_authorized(username: str | None, password: str | None) -> bool:
    return username == USERNAME and password in SCENARIOS


def _entries(scenario: str, folder: str) -> list[tuple[str, bool, int | None]] | None:
    """A folder's direct children (name, is folder, size), or None when it doesn't exist."""
    prefix = f"{folder}/" if folder else ""
    children: dict[str, tuple[bool, int | None]] = {}
    exists = folder == ""
    for file in files(scenario):
        if not file["path"].startswith(prefix):
            continue
        exists = True
        rest = file["path"][len(prefix) :]
        name, _, deeper = rest.partition("/")
        if deeper:
            children.setdefault(name, (True, None))
        else:
            children[name] = (False, file["size"])
    if not exists:
        return None
    return [(name, is_folder, size) for name, (is_folder, size) in children.items()]


def _href(path: str) -> str:
    # Spaces and most characters percent-encoded; a literal '+' left as is, as some servers do
    return quote(f"/{path}", safe="/+")


def propfind(scenario: str, path: str) -> str | None:
    """The ``207 Multi-Status`` body for a ``Depth: 1`` listing, or None for a missing path."""
    folder = path.strip("/")
    entries = _entries(scenario, folder)
    if entries is None:
        return None
    responses = [_response(_href(folder) + "/", True, None, folder.rsplit("/", 1)[-1])]
    for name, is_folder, size in entries:
        child = f"{folder}/{name}" if folder else name
        responses.append(
            _response(_href(child) + ("/" if is_folder else ""), is_folder, size, name)
        )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n<D:multistatus xmlns:D="DAV:">'
        + "".join(responses)
        + "</D:multistatus>"
    )


def _response(href: str, is_folder: bool, size: int | None, name: str) -> str:
    resource = (
        "<D:resourcetype><D:collection/></D:resourcetype>"
        if is_folder
        else "<D:resourcetype/>"
    )
    length = (
        f"<D:getcontentlength>{size}</D:getcontentlength>" if size is not None else ""
    )
    return (
        f"<D:response><D:href>{html.escape(href)}</D:href><D:propstat><D:prop>"
        f"{resource}{length}<D:displayname>{html.escape(name)}</D:displayname>"
        "</D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat></D:response>"
    )
