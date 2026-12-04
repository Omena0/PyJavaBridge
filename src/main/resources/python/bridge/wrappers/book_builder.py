from __future__ import annotations

from bridge.wrappers._core import *
from bridge.wrappers.item import Item
from bridge.wrappers.server import Server
from bridge.types import Material
from typing import Any, Dict

def _get_Item():
    from bridge.wrappers.item import Item
    return Item

class BookBuilder:
    """Build a written book item.

    Example::
        book = (BookBuilder("My Book", "Author")
                .page("Page 1 content")
                .page("Page 2 content")
                .build())

        player.open_book(book)
    """

    def __init__(self, title: str = "Book", author: str = "Server") -> None:
        """Initialise a new BookBuilder."""
        self._title = title
        self._author = author
        self._pages: list[str] = []

    def title(self, title: str) -> BookBuilder:
        """Set the book title."""
        self._title = title
        return self

    def author(self, author: str) -> BookBuilder:
        """Set the book author."""
        self._author = author
        return self

    def page(self, content: str) -> BookBuilder:
        """Add a page to the book."""
        self._pages.append(content)
        return self

    def pages(self, *contents: str) -> BookBuilder:
        """Return the list of book pages."""
        self._pages.extend(contents)
        return self

    def build(self) -> Item:
        """Build the object."""
        fields: Dict[str, Any] = {
            "type": Material.from_name("WRITTEN_BOOK"),
            "amount": 1,
            "nbt": {
                "title": self._title,
                "author": self._author,
                "pages": list(self._pages),
            },
        }
        return _get_Item()(handle=None, fields=fields)

