from unittest.mock import AsyncMock, MagicMock

import pytest

from torrra._types import Indexer, Torrent
from torrra.utils.external import ExternalOpenError
from torrra.utils.magnet import ResolvedTorrent
from torrra.widgets import search
from torrra.widgets.search import SearchContent


def make_search_content() -> tuple[SearchContent, MagicMock]:
    content = SearchContent(
        Indexer(name="jackett", url="http://indexer.test", api_key="test"),
        search_query="test",
        use_cache=False,
    )
    details_panel = MagicMock()
    content._details_panel = details_panel
    return content, details_panel


@pytest.mark.asyncio
async def test_enter_opens_resolved_magnet_in_default_app(
    monkeypatch: pytest.MonkeyPatch,
):
    content, details_panel = make_search_content()
    torrent = Torrent(
        magnet_uri="https://indexer.test/download/123",
        title="Test Movie",
        size=1.0,
        seeders=1,
        leechers=0,
        source="test",
    )
    content._selected_torrent = torrent
    details_panel.has_focus = True
    resolved_uri = "magnet:?xt=urn:btih:resolved"
    resolver = AsyncMock(return_value=ResolvedTorrent(resolved_uri))
    opener = MagicMock()
    monkeypatch.setattr(search, "resolve_torrent", resolver)
    monkeypatch.setattr(search, "open_with_default_app", opener)

    await content.key_enter()

    resolver.assert_awaited_once_with("https://indexer.test/download/123")
    opener.assert_called_once_with(resolved_uri)
    assert torrent.magnet_uri == resolved_uri


def test_external_open_error_is_shown_in_details(
    monkeypatch: pytest.MonkeyPatch,
):
    content, details_panel = make_search_content()
    torrent = Torrent(
        magnet_uri="magnet:?xt=urn:btih:test",
        title="Test Movie",
        size=1.0,
        seeders=1,
        leechers=0,
        source="test",
    )
    monkeypatch.setattr(
        search,
        "open_with_default_app",
        MagicMock(side_effect=ExternalOpenError("no handler configured")),
    )

    assert content._open_in_external_client(torrent) is False
    message = details_panel.update_content.call_args.args[0]
    assert "Could not open the torrent client" in message
    assert "no handler configured" in message


def test_cached_torrent_file_is_opened_and_reported(
    tmp_path, monkeypatch: pytest.MonkeyPatch
):
    content, details_panel = make_search_content()
    torrent = Torrent(
        magnet_uri="magnet:?xt=urn:btih:test",
        title="Test Movie",
        size=1.0,
        seeders=1,
        leechers=0,
        source="test",
    )
    backup_path = tmp_path / "test-movie.torrent"
    resolved = ResolvedTorrent(torrent.magnet_uri, backup_path)
    opener = MagicMock()
    monkeypatch.setattr(search, "open_with_default_app", opener)

    assert content._open_in_external_client(torrent, resolved) is True
    opener.assert_called_once_with(backup_path)
    message = details_panel.update_content.call_args.args[0]
    assert f"Backup: {backup_path}" in message
