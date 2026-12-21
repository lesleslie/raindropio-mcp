"""Request payload models for Raindrop.io import/export operations."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ImportSource(BaseModel):
    """Information about the source of import.

    Raindrop's REST API has no endpoint that ingests a whole bookmark file into
    an account, so the MCP import tool accepts either ready-made bookmark
    ``items`` or the raw export ``content`` (Netscape HTML or JSON) and creates
    the bookmarks through the normal raindrops endpoint.
    """

    format: str  # e.g., "netscape", "html", "json", "csv"
    source: str  # e.g., "browser", "another_service", "file"
    options: dict[str, Any] | None = None  # Additional import options
    items: list[dict[str, Any]] | None = None  # Bookmark payloads to create
    content: str | None = None  # Raw bookmark export content to parse


class ImportResult(BaseModel):
    """Result of an import operation."""

    result: bool
    imported_count: int
    skipped_count: int
    errors: list[dict[str, Any]]
    collection_id: int | None = None


class ExportFormat(BaseModel):
    """Specification for export format."""

    format: str  # e.g., "netscape", "html", "json", "csv", "markdown"
    include_highlights: bool = False
    include_notes: bool = False
    include_tags: bool = True
    collections_only: bool = False  # If True, only export collection structure


__all__ = ["ExportFormat", "ImportResult", "ImportSource"]
