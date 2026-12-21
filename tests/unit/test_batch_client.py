"""Tests for RaindropClient batch operations methods."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from raindropio_mcp.clients.raindrop_client import RaindropClient
from raindropio_mcp.config.settings import RaindropSettings
from raindropio_mcp.models import (
    BatchDeleteBookmarks,
    BatchMoveBookmarks,
    BatchOperationResponse,
    BatchTagBookmarks,
    BatchUntagBookmarks,
    BatchUpdateBookmarks,
)
from raindropio_mcp.utils.exceptions import APIError


@pytest.fixture
def settings():
    """Sample settings for testing."""
    settings = RaindropSettings(token="test_token_1234567890abcdefghijklmnopqr")
    return settings


def bookmark_payload(tags: list[str] | None = None) -> dict:
    """Build a bookmark response payload."""
    return {
        "result": True,
        "item": {
            "_id": 111,
            "link": "https://example.com",
            "title": "Example",
            "collectionId": 4,
            "tags": tags or [],
        },
    }


@pytest.mark.asyncio
async def test_batch_move_bookmarks(settings):
    """Test the batch_move_bookmarks method."""
    client = RaindropClient(settings)
    client._get = AsyncMock(return_value=bookmark_payload())
    client._put = AsyncMock(
        return_value={"result": True, "matched": 3, "modified": 3}
    )

    batch_data = BatchMoveBookmarks(bookmark_ids=[111, 222, 333], collection_id=7)

    result = await client.batch_move_bookmarks(batch_data)

    assert result.result is True
    assert result.processed_count == 3
    assert result.success_count == 3
    assert result.error_count == 0

    client._put.assert_called_once_with(
        "/raindrops/4",
        json_body={"ids": [111, 222, 333], "collection": {"$id": 7}},
    )


@pytest.mark.asyncio
async def test_batch_move_bookmarks_error(settings):
    """Test the batch_move_bookmarks method with error response."""
    client = RaindropClient(settings)
    client._get = AsyncMock(return_value=bookmark_payload())
    client._put = AsyncMock(
        return_value={"result": False, "error": "Operation failed"}
    )

    batch_data = BatchMoveBookmarks(bookmark_ids=[111, 222, 333], collection_id=4)

    with pytest.raises(APIError):
        await client.batch_move_bookmarks(batch_data)


@pytest.mark.asyncio
async def test_batch_delete_bookmarks(settings):
    """Test the batch_delete_bookmarks method."""
    client = RaindropClient(settings)
    client._get = AsyncMock(return_value=bookmark_payload())
    client._delete = AsyncMock(
        return_value={"result": True, "matched": 3, "modified": 3}
    )

    batch_data = BatchDeleteBookmarks(bookmark_ids=[111, 222, 333])

    result = await client.batch_delete_bookmarks(batch_data)

    assert result.result is True
    assert result.processed_count == 3
    assert result.success_count == 3

    client._delete.assert_called_once_with(
        "/raindrops/4", json_body={"ids": [111, 222, 333]}
    )


@pytest.mark.asyncio
async def test_batch_update_bookmarks(settings):
    """Test the batch_update_bookmarks method."""
    client = RaindropClient(settings)
    client._put = AsyncMock(return_value={"result": True})

    batch_data = BatchUpdateBookmarks(
        bookmark_ids=[111, 222, 333], title="Updated Title", tags=["new-tag"]
    )

    result = await client.batch_update_bookmarks(batch_data)

    assert result.result is True
    assert result.success_count == 3
    assert client._put.await_count == 3
    client._put.assert_any_await(
        "/raindrop/111",
        json_body={"title": "Updated Title", "tags": ["new-tag"]},
    )


@pytest.mark.asyncio
async def test_batch_tag_bookmarks(settings):
    """Test the batch_tag_bookmarks method."""
    client = RaindropClient(settings)
    client._get = AsyncMock(return_value=bookmark_payload(tags=["old-tag"]))
    client._put = AsyncMock(return_value={"result": True})

    batch_data = BatchTagBookmarks(
        bookmark_ids=[111, 222, 333], tags=["important", "readlater"]
    )

    result = await client.batch_tag_bookmarks(batch_data)

    assert result.result is True
    assert result.success_count == 3
    client._put.assert_any_await(
        "/raindrop/111",
        json_body={"tags": ["old-tag", "important", "readlater"]},
    )


@pytest.mark.asyncio
async def test_batch_untag_bookmarks(settings):
    """Test the batch_untag_bookmarks method."""
    client = RaindropClient(settings)
    client._get = AsyncMock(
        return_value=bookmark_payload(tags=["old-tag", "keep-tag"])
    )
    client._put = AsyncMock(return_value={"result": True})

    batch_data = BatchUntagBookmarks(bookmark_ids=[111, 222, 333], tags=["old-tag"])

    result = await client.batch_untag_bookmarks(batch_data)

    assert result.result is True
    assert result.success_count == 3
    client._put.assert_any_await("/raindrop/111", json_body={"tags": ["keep-tag"]})


@pytest.mark.asyncio
async def test_batch_update_records_errors(settings):
    """Per-bookmark failures are recorded instead of aborting the batch."""
    client = RaindropClient(settings)
    client._put = AsyncMock(return_value={"result": False, "error": "Nope"})

    batch_data = BatchUpdateBookmarks(bookmark_ids=[111], title="Updated Title")

    result = await client.batch_update_bookmarks(batch_data)

    assert isinstance(result, BatchOperationResponse)
    assert result.result is False
    assert result.error_count == 1
    assert result.errors is not None
