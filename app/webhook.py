"""Post process webhooks for the editor's parity suite (``/parity/webhook/{kind}``).

Each answer describes the request it got (method, query string, content type, the headers a
post process sets, and the body), so the editor's log of the response records exactly what
was sent:

- ``echo``: 200 with the description.
- ``long``: the description padded past the 255 characters a string column holds.
- ``empty``: 204 without a body.
- ``fail``: 500 with the description.
- ``fail-empty``: 500 without a body.
- ``redirect-{n}``: a 302 to ``redirect-{n-1}`` (``echo`` after the last).
- ``see-other``: a 303 to ``echo``.
- ``temporary``: a 307 to ``echo``.
"""

from __future__ import annotations

import json

from fastapi import Request, Response

# The headers a post process sends on purpose; the client's own (length, encoding,
# connection) differ by HTTP library and say nothing about the post process
HEADERS = ("accept", "content-type", "user-agent", "x-parity", "authorization")


async def respond(kind: str, request: Request) -> Response:
    if kind.startswith("redirect-"):
        hops = int(kind.removeprefix("redirect-") or 0)
        target = "echo" if hops <= 1 else f"redirect-{hops - 1}"
        return Response(
            status_code=302, headers={"Location": f"/parity/webhook/{target}"}
        )
    if kind == "see-other":
        return Response(status_code=303, headers={"Location": "/parity/webhook/echo"})
    if kind == "temporary":
        return Response(status_code=307, headers={"Location": "/parity/webhook/echo"})
    if kind == "empty":
        return Response(status_code=204)
    if kind == "fail-empty":
        return Response(status_code=500)

    body = (await request.body()).decode("utf-8", "replace")
    description = {
        "method": request.method,
        "path": request.url.path,
        "query": request.url.query,
        # Every value, as one list (RFC 9110): a header sent on two lines reads the same as
        # its values joined on one
        "headers": {
            name: ", ".join(request.headers.getlist(name))
            for name in HEADERS
            if name in request.headers
        },
        "body": body,
    }
    text = json.dumps(description, sort_keys=True)
    if kind == "long":
        text += " " + "x" * 300
    return Response(
        text, status_code=500 if kind == "fail" else 200, media_type="text/plain"
    )
