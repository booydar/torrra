"""Open torrent links with the operating system's preferred application."""

import os
import shutil
import subprocess
import sys
from os import PathLike


class ExternalOpenError(RuntimeError):
    """Raised when no system URI opener is available or launching it fails."""


def open_with_default_app(target: str | PathLike[str]) -> None:
    """Hand a URI or file path to the preferred application registered by the OS.

    On Linux this follows the freedesktop association used by desktop clients
    such as Transmission. macOS uses Launch Services, and Windows uses the
    registered URL protocol handler.
    """
    target_string = os.fspath(target)
    if not target_string:
        raise ExternalOpenError("cannot open an empty target")

    try:
        if sys.platform == "win32":
            startfile = getattr(os, "startfile", None)
            if startfile is None:
                raise ExternalOpenError("the Windows system opener is unavailable")
            startfile(target_string)
            return

        if sys.platform == "darwin":
            command = ["open", target_string]
        else:
            launcher = shutil.which("xdg-open")
            command = [launcher, target_string] if launcher else []
            if not command:
                gio = shutil.which("gio")
                command = [gio, "open", target_string] if gio else []
            if not command:
                raise ExternalOpenError(
                    "no system URI opener found (install xdg-utils or gio)"
                )

        subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except ExternalOpenError:
        raise
    except OSError as exc:
        raise ExternalOpenError(f"failed to open the torrent client: {exc}") from exc
