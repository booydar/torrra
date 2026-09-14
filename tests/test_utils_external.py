from unittest.mock import MagicMock

import pytest

from torrra.utils import external
from torrra.utils.external import ExternalOpenError, open_with_default_app


def test_open_with_default_app_uses_xdg_open(monkeypatch: pytest.MonkeyPatch):
    popen = MagicMock()
    monkeypatch.setattr(external.sys, "platform", "linux")
    monkeypatch.setattr(
        external.shutil,
        "which",
        lambda command: "/usr/bin/xdg-open" if command == "xdg-open" else None,
    )
    monkeypatch.setattr(external.subprocess, "Popen", popen)

    open_with_default_app("magnet:?xt=urn:btih:test")

    popen.assert_called_once_with(
        ["/usr/bin/xdg-open", "magnet:?xt=urn:btih:test"],
        stdout=external.subprocess.DEVNULL,
        stderr=external.subprocess.DEVNULL,
        start_new_session=True,
    )


def test_open_with_default_app_falls_back_to_gio(monkeypatch: pytest.MonkeyPatch):
    popen = MagicMock()
    monkeypatch.setattr(external.sys, "platform", "linux")
    monkeypatch.setattr(
        external.shutil,
        "which",
        lambda command: "/usr/bin/gio" if command == "gio" else None,
    )
    monkeypatch.setattr(external.subprocess, "Popen", popen)

    open_with_default_app("magnet:?xt=urn:btih:test")

    popen.assert_called_once_with(
        ["/usr/bin/gio", "open", "magnet:?xt=urn:btih:test"],
        stdout=external.subprocess.DEVNULL,
        stderr=external.subprocess.DEVNULL,
        start_new_session=True,
    )


def test_open_with_default_app_uses_macos_open(monkeypatch: pytest.MonkeyPatch):
    popen = MagicMock()
    monkeypatch.setattr(external.sys, "platform", "darwin")
    monkeypatch.setattr(external.subprocess, "Popen", popen)

    open_with_default_app("magnet:?xt=urn:btih:test")

    assert popen.call_args.args[0] == ["open", "magnet:?xt=urn:btih:test"]


def test_open_with_default_app_uses_windows_handler(monkeypatch: pytest.MonkeyPatch):
    startfile = MagicMock()
    monkeypatch.setattr(external.sys, "platform", "win32")
    monkeypatch.setattr(external.os, "startfile", startfile, raising=False)

    open_with_default_app("magnet:?xt=urn:btih:test")

    startfile.assert_called_once_with("magnet:?xt=urn:btih:test")


def test_open_with_default_app_reports_missing_linux_opener(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(external.sys, "platform", "linux")
    monkeypatch.setattr(external.shutil, "which", lambda _command: None)

    with pytest.raises(ExternalOpenError, match="no system URI opener"):
        open_with_default_app("magnet:?xt=urn:btih:test")


def test_open_with_default_app_rejects_empty_target():
    with pytest.raises(ExternalOpenError, match="empty target"):
        open_with_default_app("")
