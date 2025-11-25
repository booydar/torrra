"""Home screen with streaming support."""

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import ContentSwitcher
from typing_extensions import override

from torrra._types import Indexer
from torrra.screens.home import HomeScreen
from torrra.widgets.downloads import DownloadsContent
from torrra.widgets.search_streaming import SearchContentStreaming
from torrra.widgets.sidebar import Sidebar


class HomeScreenStreaming(HomeScreen):
    """Extended HomeScreen that uses SearchContentStreaming instead of SearchContent."""

    @override
    def compose(self) -> ComposeResult:
        with Horizontal(id="main_layout"):
            yield Sidebar(id="sidebar")
            with ContentSwitcher(initial="search_content", id="content_switcher"):
                yield DownloadsContent()
                yield SearchContentStreaming(
                    indexer=self.indexer,
                    search_query=self.search_query,
                    use_cache=self.use_cache,
                )

