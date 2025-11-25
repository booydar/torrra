"""Modal dialog for selecting a file from a multi-file torrent."""

import time

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import ListItem, ListView, Static
from typing_extensions import override


class FileSelectorDialog(ModalScreen[int | None]):
    """Modal dialog to select a specific file from a torrent."""
    
    # Prevent default bindings from the ModalScreen
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, title: str, files: list[tuple[int, str, int]]) -> None:
        """
        Initialize file selector dialog.
        
        Args:
            title: Torrent title to display
            files: List of tuples (index, filename, size_bytes)
        """
        super().__init__()
        self._title = title
        self._files = files
        self._mount_time = 0.0
        self._min_wait_seconds = 0.5  # Minimum time before allowing selection

    @override
    def compose(self) -> ComposeResult:
        with Vertical(id="file-selector-dialog"):
            yield Static(f"[b]{self._title}[/b]")
            yield Static(
                f"[dim]Select file to stream ({len(self._files)} files) - ↑/↓ to navigate, Enter to confirm, Esc to cancel[/dim]",
                classes="dialog-hint",
            )
            items = []
            for idx, filename, size_bytes in self._files:
                # Format size in human readable format
                size_str = self._format_size(size_bytes)
                # Create list item with index stored as id
                # Prefix with "file-" because IDs cannot start with a number
                items.append(
                    ListItem(
                        Static(f"[b]{idx}.[/b] {filename} [dim]({size_str})[/dim]"),
                        id=f"file-{idx}"
                    )
                )
            yield ListView(*items, id="file-list")

    def on_mount(self) -> None:
        self._mount_time = time.time()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Handle Enter key press on a list item."""
        # Prevent selections that happen too quickly after mount
        if time.time() - self._mount_time < self._min_wait_seconds:
            return
            
        if event.item and event.item.id:
            try:
                # Remove the "file-" prefix to get the actual index
                file_index = int(event.item.id.replace("file-", ""))
                self.dismiss(file_index)
            except ValueError:
                self.dismiss(None)

    def key_escape(self) -> None:
        """Close dialog without selecting."""
        self.dismiss(None)

    def _format_size(self, size_bytes: int) -> str:
        """Format bytes into human readable size."""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} PB"

