"""Fetch .gitignore templates live from github/gitignore via the GitHub API."""

from __future__ import annotations

import os

import httpx

API_LIST = "https://api.github.com/gitignore/templates"
API_TEMPLATE = "https://api.github.com/gitignore/templates/{name}"
TIMEOUT = 15.0


class GitignoreError(RuntimeError):
    """Raised when a template cannot be listed or fetched."""


def _headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    # Use a token if present to avoid the unauthenticated rate limit.
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def list_templates() -> list[str]:
    """Return the list of available template names (e.g. 'Python', 'Node')."""
    try:
        resp = httpx.get(API_LIST, headers=_headers(), timeout=TIMEOUT)
        resp.raise_for_status()
        return list(resp.json())
    except httpx.HTTPError as exc:
        raise GitignoreError(f"Could not fetch the template list: {exc}") from exc


def fetch_template(name: str) -> tuple[str, str]:
    """Fetch one template. Returns (canonical_name, source_text)."""
    try:
        resp = httpx.get(
            API_TEMPLATE.format(name=name), headers=_headers(), timeout=TIMEOUT
        )
        if resp.status_code == 404:
            raise GitignoreError(f"No gitignore template named {name!r}.")
        resp.raise_for_status()
        data = resp.json()
        return data["name"], data["source"]
    except httpx.HTTPError as exc:
        raise GitignoreError(f"Could not fetch template {name!r}: {exc}") from exc


def resolve_name(name: str, available: list[str]) -> str | None:
    """Match user input to an available template, case-insensitively."""
    lowered = name.strip().lower()
    for candidate in available:
        if candidate.lower() == lowered:
            return candidate
    return None
