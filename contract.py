"""Reusable glue so every *_manager speaks the post contract identically.

A manager's `post` subcommand is the same shape on every platform: the same
flags in, one `PostResult` JSON line out, `--dry-run` never touches the
network, exceptions become failures (not tracebacks). Rather than re-implement
that in ten packages, each manager calls:

    from social_publisher.contract import add_post_args, run_post

    sp = sub.add_parser("post")
    add_post_args(sp)
    sp.set_defaults(func=lambda a: run_post("bluesky", a, _do_post))

where `_do_post(post, dry_run) -> PostResult` is the only platform-specific
part. `run_post` handles arg→Post, dry-run/JSON emission, exit codes, and
turning any exception into `PostResult.fail`.
"""
from __future__ import annotations

import argparse
import sys
from typing import Callable

from .model import Post, PostResult


def add_post_args(p: argparse.ArgumentParser) -> None:
    """Attach the standard post flags to a manager's `post` subparser."""
    p.add_argument("--text", default="", help="post body")
    p.add_argument("--text-file", default=None, help="read body from a file")
    p.add_argument("--media", action="append", help="media path (repeatable)")
    p.add_argument("--link", default=None, help="URL to attach")
    p.add_argument("--title", default=None, help="title/headline where supported")
    p.add_argument("--tag", action="append", help="hashtag without # (repeatable)")
    p.add_argument("--dry-run", action="store_true",
                   help="validate + report intent; must NOT post")
    p.add_argument("--json", action="store_true",
                   help="emit a PostResult JSON line (the fan-out contract)")


def post_from_args(args: argparse.Namespace) -> Post:
    text = args.text
    if getattr(args, "text_file", None):
        text = open(args.text_file, encoding="utf-8").read()
    return Post(
        text=text,
        media=list(getattr(args, "media", None) or []),
        link=getattr(args, "link", None),
        title=getattr(args, "title", None),
        tags=list(getattr(args, "tag", None) or []),
    )


def emit(result: PostResult, as_json: bool) -> int:
    """Print a PostResult and return the process exit code (0 ok, 1 failed)."""
    if as_json:
        print(result.to_json())
    else:
        if result.skipped:
            print(f"[skip] {result.platform}: {result.error}")
        elif result.ok:
            print(f"[ ok ] {result.platform}: {result.url or result.id}")
        else:
            print(f"[FAIL] {result.platform}: {result.error}", file=sys.stderr)
    return 0 if result.ok else 1


def run_post(platform: str, args: argparse.Namespace,
             do_post: Callable[[Post, bool], PostResult]) -> int:
    """Run a manager's post: build Post, call do_post, emit result, never crash.

    `do_post(post, dry_run)` returns a PostResult. Any exception it raises is
    converted to PostResult.fail so the orchestrator always gets clean JSON.
    """
    post = post_from_args(args)
    try:
        result = do_post(post, bool(getattr(args, "dry_run", False)))
    except Exception as e:  # noqa: BLE001 — the boundary; report, don't propagate
        result = PostResult.fail(platform, f"{type(e).__name__}: {e}")
    return emit(result, bool(getattr(args, "json", False)))
