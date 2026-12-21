"""Tests for RaindropClient import/export operations methods."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from raindropio_mcp.clients.raindrop_client import RaindropClient
from raindropio_mcp.config.settings import RaindropSettings
from raindropio_mcp.models import ExportFormat, ImportSource
from raindropio_mcp.utils.exceptions import APIError


@pytest.fixture
def settings():
    """Sample settings for testing."""
    settings = RaindropSettings(token="test_token_1234567890abcdefghijklmnopqr")
    return settings


@pytest.mark.asyncio
async def test_import_bookmarks(settings):
    """Test importing pre-built bookmark items into a collection."""
    client = RaindropClient(settings)
    client._post = AsyncMock(
        return_value={
            "result": True,
            "items": [
                {"_id": 1, "link": "https://example.com/a", "title": "A"},
                {"_id": 2, "link": "https://example.com/b", "title": "B"},
            ],
        }
    )

    import_source = ImportSource(
        format="json",
        source="browser",
        items=[
            {"link": "https://example.com/a", "title": "A"},
            {"link": "https://example.com/b", "title": "B"},
        ],
    )

    result = await client.import_bookmarks(import_source, collection_id=123)

    assert result.result is True
    assert result.imported_count == 2
    assert result.skipped_count == 0
    assert result.collection_id == 123

    client._post.assert_called_once_with(
        "/raindrops",
        json_body={
            "items": [
                {
                    "link": "https://example.com/a",
                    "title": "A",
                    "collection": {"$id": 123},
                },
                {
                    "link": "https://example.com/b",
                    "title": "B",
                    "collection": {"$id": 123},
                },
            ]
        },
    )


@pytest.mark.asyncio
async def test_import_bookmarks_no_collection(settings):
    """Test the import_bookmarks method without specifying a collection."""
    client = RaindropClient(settings)
    client._post = AsyncMock(
        return_value={
            "result": True,
            "items": [{"_id": 1, "link": "https://example.com/a"}],
        }
    )

    import_source = ImportSource(
        format="json",
        source="another_service",
        items=[{"link": "https://example.com/a"}],
    )

    result = await client.import_bookmarks(import_source)

    assert result.result is True
    assert result.imported_count == 1
    assert result.collection_id is None
    client._post.assert_called_once_with(
        "/raindrops", json_body={"items": [{"link": "https://example.com/a"}]}
    )


@pytest.mark.asyncio
async def test_import_bookmarks_netscape_content(settings):
    """Test parsing a Netscape bookmark file and creating its bookmarks."""
    client = RaindropClient(settings)
    client._post = AsyncMock(
        return_value={"result": True, "items": [{"_id": 1}, {"_id": 2}]}
    )
    content = (
        "<!DOCTYPE NETSCAPE-Bookmark-file-1>\n"
        '<A HREF="https://example.com/a">Example A</A>\n'
        '<A HREF="https://example.com/b">Example &amp; B</A>\n'
    )
    import_source = ImportSource(format="netscape", source="browser", content=content)

    result = await client.import_bookmarks(import_source)

    assert result.imported_count == 2
    client._post.assert_called_once_with(
        "/raindrops",
        json_body={
            "items": [
                {"link": "https://example.com/a", "title": "Example A"},
                {"link": "https://example.com/b", "title": "Example & B"},
            ]
        },
    )


@pytest.mark.asyncio
async def test_import_bookmarks_missing_payload(settings):
    """Import without items or content raises a clear APIError."""
    client = RaindropClient(settings)
    import_source = ImportSource(format="netscape", source="browser")

    with pytest.raises(APIError):
        await client.import_bookmarks(import_source)


@pytest.mark.asyncio
async def test_import_bookmarks_error(settings):
    """Test the import_bookmarks method with error response."""
    client = RaindropClient(settings)
    client._post = AsyncMock(return_value={"result": False, "error": "Import failed"})

    import_source = ImportSource(
        format="json", source="browser", items=[{"link": "https://example.com/a"}]
    )

    with pytest.raises(APIError):
        await client.import_bookmarks(import_source)


@pytest.mark.asyncio
async def test_export_bookmarks(settings):
    """Test the export_bookmarks method for a specific collection."""
    text = '{"bookmarks": [{"title": "Test", "link": "https://example.com"}]}'
    client = RaindropClient(settings)
    client.request = AsyncMock(return_value=SimpleNamespace(text=text))

    export_format = ExportFormat(format="html", include_highlights=True)

    result = await client.export_bookmarks(export_format, collection_id=123)

    assert result == text
    client.request.assert_called_once_with("GET", "/raindrops/123/export.html")


@pytest.mark.asyncio
async def test_export_bookmarks_all_collections(settings):
    """Test the export_bookmarks method for all collections."""
    text = (
        "<!DOCTYPE NETSCAPE-Bookmark-file-1>\n"
        '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">'
    )
    client = RaindropClient(settings)
    client.request = AsyncMock(return_value=SimpleNamespace(text=text))

    export_format = ExportFormat(format="netscape", include_tags=True)

    result = await client.export_bookmarks(export_format)

    assert "DOCTYPE NETSCAPE-Bookmark-file-1" in result
    client.request.assert_called_once_with("GET", "/raindrops/0/export.html")


@pytest.mark.asyncio
async def test_export_bookmarks_unsupported_format(settings):
    """Unsupported export formats raise a clear APIError."""
    client = RaindropClient(settings)
    export_format = ExportFormat(format="json")

    with pytest.raises(APIError):
        await client.export_bookmarks(export_format)
