import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from torrra._types import Indexer
from torrra.widgets import search_streaming
from torrra.widgets.search_streaming import SearchContentStreaming


@pytest.mark.asyncio
async def test_stream_metadata_is_cached_and_work_dir_is_removed(
    monkeypatch: pytest.MonkeyPatch,
):
    torrent_info = MagicMock()
    torrent_info.num_files.return_value = 1
    torrent_info.file_at.return_value = SimpleNamespace(
        path="Test Movie.mkv",
        size=123,
    )

    handle = MagicMock()
    handle.has_metadata.return_value = True
    handle.get_torrent_info.return_value = torrent_info
    session = MagicMock()
    observed_temp_dirs: list[Path] = []

    def add_magnet_uri(_session, _magnet_uri, params):
        temp_dir = Path(params["save_path"])
        assert temp_dir.is_dir()
        observed_temp_dirs.append(temp_dir)
        return handle

    fake_libtorrent = SimpleNamespace(
        session=MagicMock(return_value=session),
        storage_mode_t=SimpleNamespace(storage_mode_sparse=object()),
        add_magnet_uri=add_magnet_uri,
    )
    cache = MagicMock()
    monkeypatch.setitem(sys.modules, "libtorrent", fake_libtorrent)
    monkeypatch.setattr(search_streaming, "cache_torrent_info", cache)

    content = SearchContentStreaming(
        Indexer(name="jackett", url="http://indexer.test", api_key="test"),
        search_query="test",
        use_cache=False,
    )
    files = await content._get_torrent_files("magnet:?xt=urn:btih:test")

    assert files == [(0, "Test Movie.mkv", 123)]
    cache.assert_called_once_with(torrent_info)
    assert observed_temp_dirs
    assert not observed_temp_dirs[0].exists()
