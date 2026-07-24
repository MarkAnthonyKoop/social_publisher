"""The wire contract every social platform manager speaks.

`Post` is what you want to say; `PostResult` is what came back from one
platform. Both are plain dataclasses with `to_dict`/`from_dict` so they
round-trip through JSON across the subprocess boundary (`social_publisher`
fans a Post out to many sibling `*_manager` CLIs, each returns a PostResult
as one JSON line on stdout).

No network, no platform knowledge — keep it that way. This module is the one
thing both the orchestrator and every leaf manager import, so it must stay
dependency-free and tiny.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field


@dataclass
class Post:
    """A single piece of content to broadcast.

    text:      the body. Platforms truncate/transform per their own limits.
    media:     local file paths (images/video). Empty = text-only.
    link:      a URL to attach (some platforms render a card).
    title:     headline, where the platform supports one (LinkedIn article,
               Reddit self-post title, YouTube community heading).
    tags:      hashtags/keywords without the leading '#'.
    overrides: per-platform text replacement, keyed by platform name —
               e.g. {"x": "<280-char version>"}. A platform with no entry
               uses `text`. This is how one logical Post becomes
               platform-native copy without N separate Post objects.
    """

    text: str
    media: list[str] = field(default_factory=list)
    link: str | None = None
    title: str | None = None
    tags: list[str] = field(default_factory=list)
    overrides: dict[str, str] = field(default_factory=dict)

    def text_for(self, platform: str) -> str:
        """Body to use for `platform` (its override, else the default text)."""
        return self.overrides.get(platform, self.text)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Post":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in d.items() if k in known})


@dataclass
class PostResult:
    """Outcome of posting to one platform. The JSON a manager CLI must print.

    ok=True with id/url on success; ok=False with `error` on failure. `skipped`
    marks a platform that declined to act (e.g. dry-run, or unconfigured creds)
    rather than truly failing — the orchestrator reports these distinctly.
    """

    platform: str
    ok: bool
    id: str | None = None
    url: str | None = None
    error: str | None = None
    skipped: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict())

    @classmethod
    def from_dict(cls, d: dict) -> "PostResult":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in d.items() if k in known})

    @classmethod
    def ok_result(cls, platform: str, id: str, url: str | None = None) -> "PostResult":
        return cls(platform=platform, ok=True, id=id, url=url)

    @classmethod
    def fail(cls, platform: str, error: str) -> "PostResult":
        return cls(platform=platform, ok=False, error=error)

    @classmethod
    def skip(cls, platform: str, reason: str) -> "PostResult":
        return cls(platform=platform, ok=True, skipped=True, error=reason)
