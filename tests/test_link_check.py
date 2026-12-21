#!/usr/bin/env python3
"""What verify_links.py counts as alive, and what earns a second look.

A false "dead" is the expensive mistake here: it files an issue, blocks the
"Sources checked" date, and invites somebody to replace a perfectly good
citation. Two of them came from one run in December 2026, neither a dead page:

  - EUR-Lex answered "202 Accepted" with an AWS WAF challenge instead of the
    regulation it had served an hour earlier;
  - the Texas Legislature's site gave curl nothing three times in five seconds
    and was back before the run ended.

So this pins both halves of the fix: a bot challenge is a live page, and a URL
that merely failed to answer is asked once more before it is called dead —
while a URL that answered with a real error is never given the benefit of the
doubt.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import verify_links  # noqa: E402


def main() -> int:
    # Bot protection means the page exists; a real "gone" never does.
    for code in ("200", "202", "403", "406", "429"):
        assert code in verify_links.ALIVE, f"{code} should count as alive"
    for code in ("404", "410", "000", "523"):
        assert code not in verify_links.ALIVE, f"{code} must not count as alive"
    assert not (verify_links.ALIVE & verify_links.TRANSIENT), (
        "a code cannot be both alive and worth retrying")

    first = {
        "https://example.com/fine": "200",
        "https://example.com/challenged": "202",
        "https://example.com/gone": "404",
        "https://example.com/no-answer": "000",
        "https://example.com/origin-down": "523",
    }
    asked: list[str] = []

    def fetcher(url: str) -> tuple[str, str]:
        asked.append(url)
        # The site that did not answer is back; the one whose origin is down is not.
        return ("200", "A headline") if url.endswith("no-answer") else ("523", "")

    again = verify_links.second_look(first, fetcher)
    assert sorted(asked) == ["https://example.com/no-answer", "https://example.com/origin-down"], (
        f"only unanswered URLs get a second look, asked: {asked}")
    assert again["https://example.com/no-answer"] == ("200", "A headline")
    assert again["https://example.com/origin-down"][0] == "523"

    # Folded back in, the recovered URL is alive and the others keep their verdicts.
    final = {**first, **{u: r[0] for u, r in again.items()}}
    dead = sorted(u for u, c in final.items() if c not in verify_links.ALIVE)
    assert dead == ["https://example.com/gone", "https://example.com/origin-down"], dead

    assert verify_links.second_look({"https://example.com/fine": "200"}, fetcher) == {}

    print("ok: a bot challenge counts as alive, and only unanswered URLs get a second look")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
