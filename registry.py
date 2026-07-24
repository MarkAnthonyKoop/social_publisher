"""The catalog of platforms social_publisher knows how to fan out to.

Each entry maps a short platform key (what you type in `--to bluesky,x,...`)
to the sibling package that implements the post contract, plus capability
hints the orchestrator and callers use to shape copy *before* dispatch
(char limits, whether media is required/allowed, posting status).

A platform is dispatched by shelling out to:
    python3 -m <module> post --json [--text ... --media ... --link ...]
and reading one `PostResult` JSON line from stdout. This mirrors how
edit_suite drives youtube_publisher — every manager is an independent CLI,
so heavy per-platform deps never load unless that platform is targeted.

`status` is documentation, not a gate: dispatch always attempts the call and
lets the manager report `skipped` if its creds aren't configured.
  working  — free/open API, runs today with cached creds
  gated    — needs a developer app / paid tier / OAuth approval to go live
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Platform:
    key: str
    module: str            # python -m <module>
    label: str             # human name
    max_chars: int | None  # body limit, None = effectively unbounded
    media: str             # "none" | "optional" | "image" | "required" | "video"
    status: str            # "working" | "gated"
    note: str = ""


# Order is the default fan-out order and the order shown by `platforms`.
PLATFORMS: tuple[Platform, ...] = (
    # ---- free / open APIs: fully working today ----
    Platform("bluesky", "bluesky_manager", "Bluesky", 300, "optional", "working",
             "AT Protocol app-password auth; free."),
    Platform("mastodon", "mastodon_manager", "Mastodon", 500, "optional", "working",
             "Per-instance token; free. 500 is the default instance limit."),
    Platform("reddit", "reddit_manager", "Reddit", 40000, "optional", "working",
             "Free OAuth script app; posts to a subreddit, needs --title."),

    # ---- gated: scaffolded, research documented, creds/approval needed ----
    Platform("linkedin", "linkedin_manager", "LinkedIn", 3000, "optional", "gated",
             "Marketing/Community Mgmt API; app review for w_member_social."),
    Platform("facebook", "meta_manager", "Facebook Page", 63206, "optional", "gated",
             "Graph API Page token; meta_manager handles FB + Instagram + Threads."),
    Platform("instagram", "meta_manager", "Instagram", 2200, "image", "gated",
             "IG Graph API; media required; via meta_manager."),
    Platform("threads", "meta_manager", "Threads", 500, "optional", "gated",
             "Threads Graph API; via meta_manager."),
    Platform("x", "x_manager", "X / Twitter", 280, "optional", "gated",
             "API v2; Free tier write-limited, Basic ~$200/mo for read."),
    Platform("tiktok", "tiktok_manager", "TikTok", 2200, "video", "gated",
             "Content Posting API; video required; app audit for direct post."),
    Platform("rumble", "rumble_manager", "Rumble", 10000, "video", "gated",
             "Limited/partner upload API; video; otherwise browser-driven."),
    Platform("youtube", "youtube_manager", "YouTube", 5000, "video", "working",
             "youtube_manager wraps youtube_publisher for video; needs one-time auth."),
)

_BY_KEY = {p.key: p for p in PLATFORMS}

# Convenience aliases callers might type.
_ALIASES = {
    "twitter": "x",
    "ig": "instagram",
    "fb": "facebook",
    "yt": "youtube",
    "bsky": "bluesky",
    "masto": "mastodon",
}


def resolve(key: str) -> Platform:
    """Look up a platform by key or alias. Raises KeyError with a helpful list."""
    k = key.strip().lower()
    k = _ALIASES.get(k, k)
    if k not in _BY_KEY:
        known = ", ".join(p.key for p in PLATFORMS)
        raise KeyError(f"unknown platform {key!r}. Known: {known}")
    return _BY_KEY[k]


def all_keys() -> list[str]:
    return [p.key for p in PLATFORMS]


def working_keys() -> list[str]:
    return [p.key for p in PLATFORMS if p.status == "working"]
