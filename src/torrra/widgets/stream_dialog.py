"""Modal dialog for selecting between streaming and downloading."""

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import ListItem, ListView, Static
from typing_extensions import override


class StreamOrDownloadDialog(ModalScreen[str | None]):
    """Modal dialog to choose between streaming or downloading a torrent."""

    def __init__(self, title: str) -> None:
        super().__init__()
        self._title = title

    @override
    def compose(self) -> ComposeResult:
        with Vertical(id="stream-or-download-dialog"):
            yield Static(f"[b]{self._title}[/b]")
            yield Static(
                "[dim]Select an action (↑/↓, enter to confirm, esc to cancel)[/dim]",
                classes="dialog-hint",
            )
            yield ListView(
                ListItem(Static("Download"), id="download"),
                ListItem(Static("Stream"), id="stream"),
            )

    def on_mount(self) -> None:
        self.query_one(ListView).focus()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if event.item and event.item.id:
            self.dismiss(event.item.id)

    def key_escape(self) -> None:
        self.dismiss(None)

