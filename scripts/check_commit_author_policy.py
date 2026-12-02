"""Enforce QuantEdge's split source/output commit-author policy."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


BOT_AUTHOR = "github-actions[bot]"
DEFAULT_SOURCE_AUTHOR = "vishwasgarg5"
GENERATED_PREFIXES = ("data/", "reports/", "models/", "outputs/", "artifacts/")


def is_generated_output(path: str) -> bool:
    normalized = path.replace("\\", "/").lstrip("./")
    return normalized.startswith(GENERATED_PREFIXES)


def author_is_allowed(author: str, paths: list[str], source_author: str = DEFAULT_SOURCE_AUTHOR) -> bool:
    if is_generated_output_path(paths) and author != BOT_AUTHOR:
        return False
    return author in {BOT_AUTHOR, source_author}


def is_generated_output_path(paths: list[str]) -> bool:
    return any(is_generated_output(path) for path in paths)


def _git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


def _base_ref() -> str | None:
    event_name = os.getenv("GITHUB_EVENT_NAME", "")
    if event_name == "pull_request":
        branch = os.getenv("GITHUB_BASE_REF", "main")
        return f"origin/{branch}"
    event_path = os.getenv("GITHUB_EVENT_PATH")
    if event_path and Path(event_path).exists():
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
        before = event.get("before")
        if before and set(before) != {"0"}:
            return before
    try:
        return _git("rev-parse", "HEAD^")
    except subprocess.CalledProcessError:
        return None


def check_commit_author_policy() -> int:
    base = _base_ref()
    if not base:
        print("No comparison base is available; refusing to infer commit authors.")
        return 1
    source_author = os.getenv("QUANTEDGE_ALLOWED_SOURCE_AUTHOR", DEFAULT_SOURCE_AUTHOR)
    commits = _git("rev-list", f"{base}..HEAD").splitlines()
    failures: list[str] = []
    for commit in commits:
        author = _git("show", "-s", "--format=%an", commit)
        paths = _git("diff-tree", "--no-commit-id", "--name-only", "-r", commit).splitlines()
        if not paths:
            continue
        if not author_is_allowed(author, paths, source_author):
            category = "generated data/output" if is_generated_output_path(paths) else "source/configuration"
            failures.append(f"{commit[:12]} author={author!r} category={category} paths={paths}")
    if failures:
        print("QuantEdge commit-author policy failed:")
        print("\\n".join(failures))
        return 1
    print(f"QuantEdge commit-author policy passed for {len(commits)} commit(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(check_commit_author_policy())
