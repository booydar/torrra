import httpx
import libtorrent as lt
import respx

from torrra.utils.magnet import (
    cache_torrent_info,
    resolve_magnet_uri,
    resolve_torrent,
)


def make_torrent_bytes() -> bytes:
    return lt.bencode(
        {
            b"announce": b"http://tracker.test/announce",
            b"info": {
                b"name": b"Test Movie.mkv",
                b"piece length": 16384,
                b"length": 1,
                b"pieces": b"0" * 20,
            },
        }
    )


async def test_resolve_already_magnet():
    # tests that a magnet uri is returned as is
    magnet = "magnet:?xt=urn:btih:test"
    resolved = await resolve_magnet_uri(magnet)
    assert resolved == magnet


@respx.mock
async def test_resolve_http_redirect():
    # tests that a 301/302 redirect is handled correctly
    test_url = "http://test.com/redirect"
    magnet_uri = "magnet:?xt=urn:btih:redirect"
    respx.get(test_url).mock(httpx.Response(302, headers={"location": magnet_uri}))

    resolved = await resolve_magnet_uri(test_url)
    assert resolved == magnet_uri


@respx.mock
async def test_resolve_http_error_returns_none():
    # tests that an http error results in none
    test_url = "http://test.com/error"
    respx.get(test_url).mock(side_effect=httpx.RequestError("test error"))

    resolved = await resolve_magnet_uri(test_url)
    assert resolved is None


@respx.mock
async def test_resolve_unhandled_url_returns_none():
    # tests that a normal url (e.g. html page) returns none
    test_url = "http://test.com/page.html"
    respx.get(test_url).mock(httpx.Response(200, content=b"<html></html>"))

    resolved = await resolve_magnet_uri(test_url)
    assert resolved is None


@respx.mock
async def test_resolve_torrent_file_saves_persistent_copy(tmp_path):
    test_url = "http://test.com/movie.torrent?token=abc"
    torrent_bytes = make_torrent_bytes()
    respx.get(test_url).mock(
        httpx.Response(
            200,
            content=torrent_bytes,
            headers={"content-type": "application/x-bittorrent"},
        )
    )

    resolved = await resolve_torrent(test_url, tmp_path)

    assert resolved is not None
    assert resolved.magnet_uri.startswith("magnet:")
    assert resolved.torrent_path is not None
    assert resolved.torrent_path.parent == tmp_path
    assert resolved.torrent_path.name.startswith("Test_Movie.mkv-")
    assert resolved.torrent_path.read_bytes() == torrent_bytes


def test_cache_torrent_info_is_reusable_and_stable(tmp_path):
    torrent_info = lt.torrent_info(make_torrent_bytes())

    first_path = cache_torrent_info(torrent_info, tmp_path)
    second_path = cache_torrent_info(torrent_info, tmp_path)

    assert first_path == second_path
    assert first_path.suffix == ".torrent"
    assert lt.torrent_info(str(first_path)).name() == "Test Movie.mkv"
