#!/usr/bin/env python3
"""Inject the closing-block rules into top-level Antigravity sessions only."""

import json
import sys
from pathlib import Path


def strip_frontmatter(text: str) -> str:
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return text.strip()
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            return "".join(lines[idx + 1 :]).strip()
    return text.strip()


def main() -> int:
    raw = sys.stdin.read().strip()
    payload = json.loads(raw) if raw else {}

    conversation_id = payload.get("conversationId", "")
    root_id = payload.get("rootConversationId", "")
    if root_id and conversation_id and root_id != conversation_id:
        print("{}")
        return 0

    source = Path(__file__).resolve().parents[3] / "claude" / "output-styles" / "closing-block.md"
    body = strip_frontmatter(source.read_text(encoding="utf-8"))
    if not body:
        print("{}")
        return 0

    print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": body}}]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
