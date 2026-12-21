"""Tests for RaindropClient filter operations methods."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from raindropio_mcp.clients.raindrop_client import RaindropClient
from raindropio_mcp.config.settings import RaindropSettings
from raindropio_mcp.models import BookmarkFilter
from raindropio_mcp.utils.exceptions import APIError


@pytest.fixture
def settings():
    """Sample settings for testing."""
    settings = RaindropSettings(token="test_token_1234567890abcdefghijklmnopqr")
    return settings


@pytest.fixture
def sample_search_response():
    """Sample raindrops response as returned by the API."""
    return {
        "result": True,
        "items": [
            {"_id": 123, "title": "Test Bookmark", "link": "https://example.com"}
        ],
        "count": 1,
    }


@pytest.mark.asyncio
async def test_apply_filters(settings, sample_search_response):
    """Test the apply_filters method."""
    client = RaindropClient(settings)
    client.get_json = AsyncMock(return_value=sample_search_response)

    filter_params = BookmarkFilter(
        search="AI research", tags=["important", "ai"], important=True
    )

    result = await client.apply_filters(filter_params)

    assert result.result is True
    assert len(result.items) == 1
    assert result.filters_applied == ["search", "tags", "important"]
    assert result.page == 0
    assert result.per_page == 50
    assert result.total == 1

    client.get_json.assert_called_once_with(
        "GET",
        "/raindrops/0",
        params={
            "page": 0,
            "perpage": 50,
            "search": "AI research #important #ai ❤️",
        },
    )


@pytest.mark.asyncio
async def test_apply_filters_error(settings):
    """Test the apply_filters method with error response."""
    client = RaindropClient(settings)
    client.get_json = AsyncMock(
        return_value={"result": False, "error": "Filter operation failed"}
    )

    filter_params = BookmarkFilter(search="AI research")

    with pytest.raises(APIError):
        await client.apply_filters(filter_params)


@pytest.mark.asyncio
async def test_get_filtered_bookmarks_by_collection(settings, sample_search_response):
    """Test the get_filtered_bookmarks_by_collection method."""
    client = RaindropClient(settings)
    client.get_json = AsyncMock(return_value=sample_search_response)

    filter_params = BookmarkFilter(tags=["important"], favorite=True)

    result = await client.get_filtered_bookmarks_by_collection(5, filter_params)

    assert result.result is True
    assert len(result.items) == 1
    assert result.filters_applied == ["tags", "favorite"]

    client.get_json.assert_called_once_with(
        "GET",
        "/raindrops/5",
        params={"page": 0, "perpage": 50, "search": "#important ❤️"},
    )


@pytest.mark.asyncio
async def test_apply_filters_date_and_domain(settings, sample_search_response):
    """Date and domain filters become Raindrop search operators."""
    client = RaindropClient(settings)
    client.get_json = AsyncMock(return_value=sample_search_response)

    filter_params = BookmarkFilter(
        created_after="2024-01-01",
        created_before="2025-01-01",
        domain="example.com",
        has_note=True,
    )

    result = await client.apply_filters(filter_params)

    assert result.filters_applied == [
        "created_after",
        "created_before",
        "domain",
        "has_note",
    ]
    client.get_json.assert_called_once_with(
        "GET",
        "/raindrops/0",
        params={
            "page": 0,
            "perpage": 50,
            "search": "created:>2024-01-01 created:<2025-01-01 domain:example.com",
        },
    )
