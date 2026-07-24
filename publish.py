"""Fan a single Post out to many platforms concurrently.

The core of the package. Given a Post and a list of platform keys, spawn each
platform's manager CLI in parallel (one thread + one subprocess per platform),
collect the `PostResult` JSON each prints, and return them together. One slow
or broken platform never blocks the others, and never takes down the batch —
a non-zero exit or unparseable output becomes a failed PostResult, not an
exception.

This is deliberately transport-by-subprocess (not in-process imports): it
matches the toolkit idiom (edit_suite → `python3 -m youtube_publisher`), keeps
each platform's dependencies isolated, and means a hanging platform can be
timed out and killed without corrupting the orchestrator.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from .model import Post, PostResult
from .registry import Platform, resolve

DEFAULT_TIMEOUT = 180  # seconds per platform; media uploads can be slow


def _build_argv(platform: Platform, post: Post, dry_run: bool) -> list[str]:
    argv = [sys.executable, "-m", platform.module, "post", "--json",
            "--text", post.text_for(platform.key)]
    for m in post.media:
        argv += ["--media", m]
    if post.link:
        argv += ["--link", post.link]
    if post.title:
        argv += ["--title", post.title]
    for t in post.tags:
        argv += ["--tag", t]
    if dry_run:
        argv += ["--dry-run"]
    return argv


def post_one(platform_key: str, post: Post, dry_run: bool = False,
             timeout: int = DEFAULT_TIMEOUT) -> PostResult:
    """Dispatch to a single platform. Always returns a PostResult, never raises."""
    try:
        platform = resolve(platform_key)
    except KeyError as e:
        return PostResult.fail(platform_key, str(e))

    argv = _build_argv(platform, post, dry_run)
    # Tell the manager which registry key it was invoked as. Managers that serve
    # several platforms from one module (e.g. meta_manager → facebook/instagram/
    # threads) read this to pick the right surface; single-platform managers
    # ignore it. Keeps the post contract's argv identical across platforms.
    env = {**os.environ, "SOCIAL_PUBLISHER_PLATFORM": platform.key}
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                              env=env)
    except subprocess.TimeoutExpired:
        return PostResult.fail(platform.key, f"timed out after {timeout}s")
    except FileNotFoundError:
        return PostResult.fail(platform.key, f"manager not installed: {platform.module}")

    # The contract: the manager prints exactly one PostResult JSON object as the
    # last non-empty stdout line. Anything else means the manager misbehaved.
    line = _last_json_line(proc.stdout)
    if line is not None:
        try:
            return PostResult.from_dict(line)
        except (TypeError, ValueError):
            pass

    detail = (proc.stderr or proc.stdout or "no output").strip()[:500]
    if proc.returncode != 0:
        return PostResult.fail(platform.key, f"exit {proc.returncode}: {detail}")
    return PostResult.fail(platform.key, f"no PostResult on stdout: {detail}")


def _last_json_line(stdout: str) -> dict | None:
    for line in reversed(stdout.strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return None


def fan_out(post: Post, platforms: list[str], dry_run: bool = False,
            timeout: int = DEFAULT_TIMEOUT,
            max_workers: int = 8) -> list[PostResult]:
    """Post concurrently to every platform in `platforms`. Order preserved."""
    if not platforms:
        return []
    with ThreadPoolExecutor(max_workers=min(max_workers, len(platforms))) as ex:
        results = list(ex.map(
            lambda k: post_one(k, post, dry_run=dry_run, timeout=timeout),
            platforms,
        ))
    return results
