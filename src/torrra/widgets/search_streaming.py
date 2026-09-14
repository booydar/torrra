"""Search widget with streaming support via TorrServer."""

import subprocess
import tempfile
import time
from contextlib import suppress
from typing import Any
from urllib.parse import quote

from textual import work
from typing_extensions import override

from torrra.core.config import get_config
from torrra.utils.magnet import cache_torrent_info, resolve_torrent
from torrra.widgets.file_selector_dialog import FileSelectorDialog
from torrra.widgets.search import SearchContent
from torrra.widgets.stream_dialog import StreamOrDownloadDialog


class SearchContentStreaming(SearchContent):
    """Extended SearchContent that supports streaming via TorrServer."""

    @override
    async def key_enter(self) -> None:
        """Show a dialog to choose between the torrent client and streaming."""
        if not self._details_panel.has_focus:
            return

        torrent = self._selected_torrent
        if not torrent:
            return

        # resolve magnet URI
        raw_magnet_uri = torrent.magnet_uri
        resolved = await resolve_torrent(raw_magnet_uri)

        if resolved is None:
            return

        # update with resolved magnet_uri
        torrent.magnet_uri = resolved.magnet_uri

        # Show dialog to choose between the system client and streaming
        dialog_title = torrent.title
        choice = await self.app.push_screen_wait(StreamOrDownloadDialog(dialog_title))

        if choice == "stream":
            self._stream_via_torrserver(resolved.magnet_uri)
        elif choice == "external":
            self._open_in_external_client(torrent, resolved)

    @work(exclusive=True)
    async def _stream_via_torrserver(self, magnet_uri: str) -> None:
        """Stream torrent via TorrServer and open in mpv."""
        config = get_config()
        torrserver_url = config.get("general.torrserver_url", "http://localhost:8090")
        mpv_command = config.get("general.mpv_command", "mpv")
        wait_seconds = config.get("general.torrserver_wait_seconds", 3)
        
        # Show loading message
        self._details_panel.update_content(
            f"[b]{self._selected_torrent.title}[/b]\n\n"
            "[b $success]Fetching torrent metadata...[/]\n\n"
            "[dim]Please wait...[/dim]"
        )

        # Get file list from torrent metadata
        files = await self._get_torrent_files(magnet_uri)
        
        if not files:
            self._details_panel.update_content(
                f"[b]{self._selected_torrent.title}[/b]\n\n"
                "[$error]Failed to fetch torrent metadata[/]\n\n"
                "[dim]Press 'esc' to close this panel.[/dim]"
            )
            return

        # If multiple files, show file selector
        file_index = 0
        if len(files) > 1:
            selected_index = await self.app.push_screen_wait(
                FileSelectorDialog(self._selected_torrent.title, files)
            )
            
            if selected_index is None:
                # User cancelled
                self._details_panel.update_content(
                    f"[b]{self._selected_torrent.title}[/b]\n\n"
                    "Streaming cancelled.\n\n"
                    "[dim]Press 'esc' to close this panel.[/dim]"
                )
                return
            file_index = selected_index

        # Build the stream URL
        params: dict[str, Any] = {"link": magnet_uri, "play": "1", "index": str(file_index + 1)}
        stream_endpoint = torrserver_url.rstrip("/") + "/stream"
        query = "&".join(
            f"{key}={quote(str(value), safe='')}"
            if isinstance(value, str)
            else f"{key}={value}"
            for key, value in params.items()
        )
        stream_url = f"{stream_endpoint}?{query}"

        # Show waiting status
        selected_file_name = None
        if len(files) > 1:
            for idx, filename, _ in files:
                if idx == file_index:
                    selected_file_name = filename
                    break
        
        if selected_file_name:
            self._details_panel.update_content(
                f"[b]{self._selected_torrent.title}[/b]\n\n"
                f"[b $success]Selected:[/] {selected_file_name}\n\n"
                f"Waiting {wait_seconds} seconds for TorrServer...\n\n"
                "[dim]Press 'esc' to close this panel.[/dim]"
            )
        else:
            self._details_panel.update_content(
                f"[b]{self._selected_torrent.title}[/b]\n\n"
                f"Waiting {wait_seconds} seconds for TorrServer...\n\n"
                "[dim]Press 'esc' to close this panel.[/dim]"
            )
        
        # Wait for TorrServer to buffer
        import asyncio
        await asyncio.sleep(wait_seconds)
        
        # Update to launching status
        self._details_panel.update_content(
            f"[b]{self._selected_torrent.title}[/b]\n\n"
            "[b $success]Launching mpv...[/]\n\n"
            "[dim]Press 'esc' to close this panel.[/dim]"
        )

        # Launch mpv
        self._launch_mpv(mpv_command, stream_url)

    async def _get_torrent_files(self, magnet_uri: str) -> list[tuple[int, str, int]]:
        """
        Fetch file list from torrent metadata using libtorrent.
        
        Returns:
            List of tuples (index, filename, size_bytes)
        """
        try:
            import libtorrent as lt
        except ImportError:
            return [(0, "video", 0)]

        try:
            session = lt.session()
            session.listen_on(6881, 6891)

            with tempfile.TemporaryDirectory(prefix="torrra-metadata-") as temp_dir:
                params = {
                    "save_path": temp_dir,
                    "storage_mode": lt.storage_mode_t.storage_mode_sparse,
                }

                handle = lt.add_magnet_uri(session, magnet_uri, params)

                # Wait for metadata (max 30 seconds)
                max_wait = 30
                wait_time = 0
                while not handle.has_metadata() and wait_time < max_wait:
                    time.sleep(0.5)
                    wait_time += 0.5

                if not handle.has_metadata():
                    session.remove_torrent(handle)
                    return []

                torrent_info = handle.get_torrent_info()
                with suppress(Exception):
                    cache_torrent_info(torrent_info)

                files_list = []

                # Get all files
                for i in range(torrent_info.num_files()):
                    file_entry = torrent_info.file_at(i)
                    files_list.append((i, file_entry.path, file_entry.size))

                session.remove_torrent(handle)
            
            return files_list if files_list else [(0, "video", 0)]
            
        except Exception:
            return []

    def _launch_mpv(self, command: str, stream_url: str) -> None:
        """Launch mpv with the stream URL."""
        try:
            full_command = f'{command} "{stream_url}"'
            
            subprocess.Popen(
                full_command,
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            
        except FileNotFoundError:
            self._details_panel.update_content(
                f"[b]{self._selected_torrent.title}[/b]\n\n"
                "[$error]mpv not found[/]\n\n"
                "[dim]Make sure mpv is installed.[/dim]\n"
                "[dim]Press 'esc' to close this panel.[/dim]"
            )
        except Exception as e:
            self._details_panel.update_content(
                f"[b]{self._selected_torrent.title}[/b]\n\n"
                f"[$error]Failed to launch mpv[/]\n\n"
                f"[dim]{str(e)}[/dim]\n"
                "[dim]Press 'esc' to close this panel.[/dim]"
            )
