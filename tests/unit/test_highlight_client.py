"""Tests for RaindropClient highlight methods."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from raindropio_mcp.clients.raindrop_client import RaindropClient
from raindropio_mcp.config.settings import RaindropSettings
from raindropio_mcp.models import Highlight, HighlightCreate, HighlightUpdate
from raindropio_mcp.utils.exceptions import APIError


@pytest.fixture
def settings():
    """Sample settings for testing."""
    settings = RaindropSettings(token="test_token_1234567890abcdefghijklmnopqr")
    return settings


@pytest.fixture
def sample_highlight():
    """Sample highlight for testing."""
    return Highlight(
        id="hl123",
        bookmark_id=456,
        text="Sample highlight text",
        note="Sample note",
        color="yellow",
    )


def bookmark_payload(highlights: list[dict]) -> dict:
    """Build a bookmark response with nested highlights."""
    return {
        "result": True,
        "item": {
            "_id": 456,
            "link": "https://example.com",
            "title": "Example",
            "highlights": highlights,
        },
    }


@pytest.mark.asyncio
async def test_list_highlights(settings, sample_highlight):
    """Test the list_highlights method."""
    client = RaindropClient(settings)
    client._get = AsyncMock(
        return_value=bookmark_payload([sample_highlight.model_dump(by_alias=True)])
    )

    result = await client.list_highlights(456)  # bookmark_id

    assert len(result) == 1
    assert result[0].id == "hl123"
    assert result[0].text == "Sample highlight text"

    client._get.assert_called_once_with("/raindrop/456")


@pytest.mark.asyncio
async def test_list_highlights_error(settings):
    """Test the list_highlights method with error response."""
    client = RaindropClient(settings)
    client._get = AsyncMock(
        return_value={"result": False, "items": [], "error": "Not found"}
    )

    with pytest.raises(APIError):
        await client.list_highlights(456)


@pytest.mark.asyncio
async def test_get_highlight(settings):
    """Test the get_highlight method."""
    client = RaindropClient(settings)
    client._get = AsyncMock(
        return_value={
            "result": True,
            "items": [
                {
                    "_id": "hl123",
                    "text": "Sample highlight text",
                    "note": "Sample note",
                    "color": "yellow",
                    "raindropRef": 456,
                }
            ],
            "count": 1,
        }
    )

    result = await client.get_highlight("hl123")  # highlight_id

    assert result.id == "hl123"
    assert result.text == "Sample highlight text"
    assert result.bookmark_id == 456

    client._get.assert_called_once_with(
        "/highlights", params={"page": 0, "perpage": 50}
    )


@pytest.mark.asyncio
async def test_get_highlight_error(settings):
    """Test the get_highlight method with error response."""
    client = RaindropClient(settings)
    client._get = AsyncMock(return_value={"result": False, "error": "Not found"})

    with pytest.raises(APIError):
        await client.get_highlight("hl123")


@pytest.mark.asyncio
async def test_create_highlight(settings):
    """Test the create_highlight method."""
    client = RaindropClient(settings)
    created = {
        "_id": "hl-new",
        "text": "New highlight text",
        "color": "blue",
        "raindropId": 456,
    }
    client._put = AsyncMock(return_value=bookmark_payload([created]))

    highlight_data = HighlightCreate(text="New highlight text", color="blue")

    result = await client.create_highlight(456, highlight_data)  # bookmark_id and data

    assert result.id == "hl-new"
    assert result.text == "New highlight text"

    client._put.assert_called_once_with(
        "/raindrop/456",
        json_body={"highlights": [{"text": "New highlight text", "color": "blue"}]},
    )


@pytest.mark.asyncio
async def test_create_highlight_error(settings):
    """Test the create_highlight method with error response."""
    client = RaindropClient(settings)
    client._put = AsyncMock(
        return_value={"result": False, "error": "Creation failed"}
    )

    highlight_data = HighlightCreate(text="New highlight text")

    with pytest.raises(APIError):
        await client.create_highlight(456, highlight_data)


@pytest.mark.asyncio
async def test_update_highlight(settings):
    """Test the update_highlight method."""
    client = RaindropClient(settings)
    client._get = AsyncMock(
        return_value={
            "result": True,
            "items": [
                {
                    "_id": "hl123",
                    "text": "Sample highlight text",
                    "raindropRef": 456,
                }
            ],
            "count": 1,
        }
    )
    updated = {
        "_id": "hl123",
        "text": "Updated highlight text",
        "color": "red",
        "raindropId": 456,
    }
    client._put = AsyncMock(return_value=bookmark_payload([updated]))

    highlight_data = HighlightUpdate(text="Updated highlight text", color="red")

    result = await client.update_highlight("hl123", highlight_data)

    assert result.id == "hl123"
    assert result.text == "Updated highlight text"

    client._put.assert_called_once_with(
        "/raindrop/456",
        json_body={
            "highlights": [
                {
                    "_id": "hl123",
                    "text": "Updated highlight text",
                    "color": "red",
                }
            ]
        },
    )


@pytest.mark.asyncio
async def test_update_highlight_error(settings):
    """Test the update_highlight method with error response."""
    client = RaindropClient(settings)
    client._get = AsyncMock(
        return_value={
            "result": True,
            "items": [
                {"_id": "hl123", "text": "Sample highlight text", "raindropRef": 456}
            ],
            "count": 1,
        }
    )
    client._put = AsyncMock(return_value={"result": False, "error": "Update failed"})

    highlight_data = HighlightUpdate(text="Updated highlight text")

    with pytest.raises(APIError):
        await client.update_highlight("hl123", highlight_data)


@pytest.mark.asyncio
async def test_delete_highlight(settings):
    """Test the delete_highlight method."""
    client = RaindropClient(settings)
    client._get = AsyncMock(
        return_value={
            "result": True,
            "items": [
                {"_id": "hl123", "text": "Sample highlight text", "raindropRef": 456}
            ],
            "count": 1,
        }
    )
    client._put = AsyncMock(return_value=bookmark_payload([]))

    result = await client.delete_highlight("hl123")

    assert result is True

    client._put.assert_called_once_with(
        "/raindrop/456",
        json_body={"highlights": [{"_id": "hl123", "text": ""}]},
    )


@pytest.mark.asyncio
async def test_delete_highlight_error(settings):
    """Test the delete_highlight method with error response."""
    client = RaindropClient(settings)
    client._get = AsyncMock(
        return_value={
            "result": True,
            "items": [
                {"_id": "hl123", "text": "Sample highlight text", "raindropRef": 456}
            ],
            "count": 1,
        }
    )
    client._put = AsyncMock(
        return_value={"result": False, "error": "Deletion failed"}
    )

    with pytest.raises(APIError):
        await client.delete_highlight("hl123")
