import hashlib
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
import libtorrent as lt

from torrra.core.config import DEFAULT_TORRENT_CACHE_PATH, get_config


@dataclass(frozen=True)
class ResolvedTorrent:
    """A magnet URI and an optional persistent copy of its metainfo file."""

    magnet_uri: str
    torrent_path: Path | None = None


def get_torrent_cache_dir() -> Path:
    """Return the configured directory used for fallback .torrent files."""
    configured = get_config().get(
        "general.torrent_cache_path", str(DEFAULT_TORRENT_CACHE_PATH)
    )
    return Path(str(configured)).expanduser()


def cache_torrent_bytes(
    content: bytes,
    cache_dir: Path | None = None,
) -> Path:
    """Validate and persist torrent metainfo, returning its stable cache path."""
    torrent_info = lt.torrent_info(content)
    target_dir = cache_dir or get_torrent_cache_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", torrent_info.name()).strip("._")
    safe_name = safe_name[:100] or "torrent"
    digest = hashlib.sha256(content).hexdigest()[:12]
    target_path = target_dir / f"{safe_name}-{digest}.torrent"
    if target_path.exists():
        return target_path

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{safe_name}-",
        suffix=".tmp",
        dir=target_dir,
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(file_descriptor, "wb") as temporary_file:
            temporary_file.write(content)
        os.replace(temporary_path, target_path)
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise

    return target_path


def cache_torrent_info(
    torrent_info: lt.torrent_info,
    cache_dir: Path | None = None,
) -> Path:
    """Create and cache a .torrent file from metadata fetched via a magnet."""
    metainfo = lt.create_torrent(torrent_info).generate()
    # libtorrent inserts the current time; removing it makes the cache name stable.
    metainfo.pop(b"creation date", None)
    return cache_torrent_bytes(lt.bencode(metainfo), cache_dir)


async def resolve_torrent(
    input_uri: str,
    cache_dir: Path | None = None,
    *,
    _redirects_remaining: int = 3,
) -> ResolvedTorrent | None:
    """Resolve an indexer result and retain any available torrent metainfo."""
    if input_uri.startswith("magnet:"):
        return ResolvedTorrent(input_uri)

    try:
        async with httpx.AsyncClient(follow_redirects=False) as client:
            response = await client.get(input_uri)

        if response.status_code in (301, 302, 303, 307, 308):
            location = response.headers.get("location")
            if not location:
                return None
            if location.startswith("magnet:"):
                return ResolvedTorrent(location)
            if _redirects_remaining <= 0:
                return None
            return await resolve_torrent(
                urljoin(input_uri, location),
                cache_dir,
                _redirects_remaining=_redirects_remaining - 1,
            )

        response.raise_for_status()
        content_type = response.headers.get("content-type", "").lower()
        url_path = urlparse(input_uri).path.lower()
        if "application/x-bittorrent" not in content_type and not url_path.endswith(
            ".torrent"
        ):
            return None

        torrent_info = lt.torrent_info(response.content)
        magnet_uri = lt.make_magnet_uri(torrent_info)
        torrent_path: Path | None = None
        try:
            torrent_path = cache_torrent_bytes(response.content, cache_dir)
        except OSError as exc:
            print(f"could not cache torrent metainfo: {exc}")

        return ResolvedTorrent(magnet_uri, torrent_path)
    except (httpx.HTTPError, OSError, RuntimeError, TypeError, ValueError) as exc:
        print(f"an unexpected error occurred: {exc}")
        return None


async def resolve_magnet_uri(
    input_uri: str,
    cache_dir: Path | None = None,
) -> str | None:
    """Backward-compatible helper returning only the resolved magnet URI."""
    resolved = await resolve_torrent(input_uri, cache_dir)
    return resolved.magnet_uri if resolved else None
