"""social_publisher — broadcast one Post to many social platforms at once.

The hub of the marketing toolkit. It owns the *contract* every platform
manager speaks (`Post` in, `PostResult` out) and the concurrent fan-out that
dispatches a post to every targeted platform simultaneously.

    from social_publisher import Post, fan_out
    results = fan_out(Post(text="ship day!", link="https://example.com"),
                      platforms=["bluesky", "mastodon", "linkedin"])

Each platform is implemented by a sibling `*_manager` package exposing a
`post` subcommand; see registry.PLATFORMS. To add a platform, write the
manager and add one row to the registry — nothing here changes.
"""
from .contract import add_post_args, emit, post_from_args, run_post
from .model import Post, PostResult
from .publish import fan_out, post_one
from .registry import PLATFORMS, Platform, all_keys, resolve, working_keys

__all__ = [
    "Post",
    "PostResult",
    "fan_out",
    "post_one",
    "PLATFORMS",
    "Platform",
    "resolve",
    "all_keys",
    "working_keys",
    "add_post_args",
    "post_from_args",
    "run_post",
    "emit",
]
__version__ = "0.1.0"
