"""What a chat has made to look at that the person has not opened: the pages, wireframes,
write-ups and images its replies link on a "🆕 **New (2):** 📐 [name](link) · …" line.

Only links the instrument-links plugin (../instrument-links) handles count, since it
records each click in OPENED and no other click can be seen.
"""

import os
import re
from datetime import datetime
from urllib.parse import unquote, unquote_plus

# One click a line: when, in milliseconds, and the link.
OPENED = os.path.expanduser("~/.local/state/agent-tabs/opened")
KINDS = ("📐", "📄", "📝", "🖼️", "🎬")
LINK = re.compile(r"(" + "|".join(KINDS) + r")?\s*\[[^\]]*\]\(((?:https://(?:www\.)?instrument\.work/open#|instrument://)[^)\s]+)\)")


def places(link):
    """The files and pages a link opens. One link can open several, and the same file
    has more than one form of link."""
    if link.startswith("instrument://file/"):
        found = [unquote(link.removeprefix("instrument://file").split("?")[0]).replace("/~/", "~/", 1)]
    else:
        rest = re.split(r"[#?]", link, maxsplit=1)[-1]
        pairs = [pair.partition("=") for pair in rest.split("&")]
        found = [unquote_plus(value) for key, _, value in pairs if key in ("f", "left", "right", "path", "page") and value]
        found = found or [unquote(rest)]
    return {os.path.expanduser(place) for place in found}


def opened():
    """When each place was last opened: {place: seconds}."""
    found = {}
    try:
        with open(OPENED) as stored:
            for line in stored:
                when, _, link = line.strip().partition(" ")
                if when.isdigit() and link:
                    found.update(dict.fromkeys(places(link), int(when) / 1000))
    except FileNotFoundError:
        pass
    return found


def unopened(messages, clicks):
    """The kinds of what a chat linked since the person last wrote and they have not
    opened, counted above one: "📐2📄"."""
    made = {}
    for entry in messages:
        if (entry.get("origin") or {}).get("kind") == "human":
            made = {}
        content = entry["message"].get("content")
        if entry["type"] != "assistant" or not isinstance(content, list):
            continue
        when = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).timestamp()
        text = "\n".join(part["text"] for part in content if part.get("type") == "text")
        for line in re.findall(r"^🆕.*", text, re.M):
            kind = "📄"
            for named, link in LINK.findall(line):
                kind = named or kind
                # A later reply repeats what an earlier one made.
                made.setdefault(frozenset(places(link)), (kind, when))
    left = [kind for where, (kind, when) in made.items() if not any(clicks.get(place, 0) >= when for place in where)]
    return "".join(f"{kind}{left.count(kind) if left.count(kind) > 1 else ''}" for kind in KINDS if kind in left)
