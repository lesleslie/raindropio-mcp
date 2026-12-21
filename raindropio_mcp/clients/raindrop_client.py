"""High-level async client for the Raindrop.io REST API."""

from __future__ import annotations

import html as html_lib
import json as json_lib
import logging
import re
from dataclasses import dataclass
from typing import Any

from raindropio_mcp.clients.base_client import BaseHTTPClient
from raindropio_mcp.config.settings import RaindropSettings, get_settings
from raindropio_mcp.models import (
    BatchDeleteBookmarks,
    BatchMoveBookmarks,
    BatchOperationResponse,
    BatchTagBookmarks,
    BatchUntagBookmarks,
    BatchUpdateBookmarks,
    Bookmark,
    BookmarkCreate,
    BookmarkFilter,
    BookmarkResponse,
    BookmarksResponse,
    BookmarkUpdate,
    Collection,
    CollectionCreate,
    CollectionResponse,
    CollectionsResponse,
    CollectionUpdate,
    ExportFormat,
    FilteredBookmarksResponse,
    Highlight,
    HighlightCreate,
    HighlightsResponse,
    HighlightUpdate,
    ImportResult,
    ImportSource,
    Tag,
    TagsResponse,
    User,
    UserResponse,
)
from raindropio_mcp.utils.exceptions import APIError

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class PaginatedBookmarks:
    """Paginated list of bookmarks."""

    items: list[Bookmark]
    count: int
    collection_id: int | None
    page: int
    per_page: int


class RaindropClient(BaseHTTPClient):
    """Typed wrapper around the Raindrop.io API."""

    def __init__(
        self,
        settings: RaindropSettings | None = None,
        *,
        token: str | None = None,
    ) -> None:
        """Construct a client.

        Args:
            settings: Pre-loaded ``RaindropSettings``. Takes precedence over
                ``token`` when both are provided.
            token: Convenience kwarg — equivalent to passing
                ``settings=RaindropSettings(token=token)``. Retained for
                backward compatibility with tests and external callers that
                historically passed ``RaindropClient(token=...)`` directly.
        """
        if settings is None:
            if token is None:
                settings = get_settings()
            else:
                settings = RaindropSettings(token=token)
        super().__init__(settings)
        self._page_defaults = {"page": 0, "perpage": 50}

    async def get_me(self) -> User:
        payload = await self._get("/user")
        response = UserResponse.model_validate(payload)
        if not response.result or response.user is None:
            raise APIError("Unexpected response from /user", response_data=payload)
        return response.user

    async def list_collections(self) -> list[Collection]:
        payload = await self._get("/collections")
        response = CollectionsResponse.model_validate(payload)
        if not response.result:
            raise APIError("Failed to list collections", response_data=payload)
        return response.items

    async def get_collection(self, collection_id: int) -> Collection:
        payload = await self._get(f"/collection/{collection_id}")
        response = CollectionResponse.model_validate(payload)
        if not response.result or response.collection is None:
            raise APIError(
                f"Collection {collection_id} not returned",
                response_data=payload,
            )
        return response.collection

    async def create_collection(self, data: CollectionCreate) -> Collection:
        payload = await self._post(
            "/collection",
            json_body=data.model_dump(exclude_none=True, by_alias=True),
        )
        response = CollectionResponse.model_validate(payload)
        if not response.result or response.collection is None:
            raise APIError("Collection creation failed", response_data=payload)
        return response.collection

    async def update_collection(
        self, collection_id: int, data: CollectionUpdate
    ) -> Collection:
        payload = await self._put(
            f"/collection/{collection_id}",
            json_body=data.model_dump(exclude_none=True, by_alias=True),
        )
        response = CollectionResponse.model_validate(payload)
        if not response.result or response.collection is None:
            raise APIError(
                f"Collection {collection_id} update failed",
                response_data=payload,
            )
        return response.collection

    async def delete_collection(self, collection_id: int) -> bool:
        payload = await self._delete(f"/collection/{collection_id}")
        if not payload.get("result", False):
            raise APIError(
                f"Failed to delete collection {collection_id}",
                response_data=payload,
            )
        return True

    async def list_bookmarks(
        self,
        collection_id: int,
        *,
        page: int | None = None,
        per_page: int | None = None,
        search: str | None = None,
        sort: str | None = None,
    ) -> PaginatedBookmarks:
        params: dict[str, Any] = {
            "page": page if page is not None else self._page_defaults["page"],
            "perpage": per_page
            if per_page is not None
            else self._page_defaults["perpage"],
        }
        if search:
            params["search"] = search
        if sort:
            params["sort"] = sort

        payload = await self._get(
            f"/raindrops/{collection_id}",
            params=params,
        )
        response = BookmarksResponse.model_validate(payload)
        if not response.result:
            raise APIError(
                f"Failed to list bookmarks in collection {collection_id}",
                response_data=payload,
            )
        return PaginatedBookmarks(
            items=response.items,
            count=response.count or len(response.items),
            collection_id=response.collection_id,
            page=params["page"],
            per_page=params["perpage"],
        )

    async def search_bookmarks(
        self,
        query: str,
        *,
        page: int | None = None,
        per_page: int | None = None,
    ) -> PaginatedBookmarks:
        params: dict[str, Any] = {
            "search": query,
            "page": page if page is not None else self._page_defaults["page"],
            "perpage": per_page
            if per_page is not None
            else self._page_defaults["perpage"],
        }
        payload = await self._get("/raindrops/0", params=params)
        response = BookmarksResponse.model_validate(payload)
        if not response.result:
            raise APIError("Bookmark search failed", response_data=payload)
        return PaginatedBookmarks(
            items=response.items,
            count=response.count or len(response.items),
            collection_id=response.collection_id,
            page=params["page"],
            per_page=params["perpage"],
        )

    async def get_bookmark(self, bookmark_id: int) -> Bookmark:
        payload = await self._get(f"/raindrop/{bookmark_id}")
        response = BookmarkResponse.model_validate(payload)
        if not response.result or response.item is None:
            raise APIError(
                f"Failed to load bookmark {bookmark_id}",
                response_data=payload,
            )
        return response.item

    async def create_bookmark(
        self, collection_id: int, data: BookmarkCreate
    ) -> Bookmark:
        body = data.model_dump(exclude_none=True, by_alias=True)
        body["collection"] = {"$id": collection_id}
        payload = await self._post("/raindrop", json_body=body)
        response = BookmarkResponse.model_validate(payload)
        if not response.result or response.item is None:
            raise APIError(
                "Bookmark creation failed",
                response_data=payload,
            )
        return response.item

    async def update_bookmark(self, bookmark_id: int, data: BookmarkUpdate) -> Bookmark:
        body = data.model_dump(exclude_none=True, by_alias=True)
        collection_id = body.pop("collectionId", None)
        if collection_id is not None:
            body["collection"] = {"$id": collection_id}
        payload = await self._put(
            f"/raindrop/{bookmark_id}",
            json_body=body,
        )
        response = BookmarkResponse.model_validate(payload)
        if not response.result or response.item is None:
            raise APIError(
                f"Bookmark {bookmark_id} update failed",
                response_data=payload,
            )
        return response.item

    async def delete_bookmark(self, bookmark_id: int) -> bool:
        payload = await self._delete(f"/raindrop/{bookmark_id}")
        if not payload.get("result", False):
            raise APIError(
                f"Failed to delete bookmark {bookmark_id}",
                response_data=payload,
            )
        return True

    async def list_tags(self) -> list[Tag]:
        payload = await self._get("/tags")
        response = TagsResponse.model_validate(payload)
        if not response.result:
            raise APIError("Failed to list tags", response_data=payload)
        return response.items

    async def rename_tag(self, source_tag: str, new_tag: str) -> bool:
        payload = await self._put(
            "/tags",
            json_body={"tags": [source_tag], "replace": new_tag},
        )
        if not payload.get("result", False):
            raise APIError(
                f"Failed to rename tag '{source_tag}' to '{new_tag}'",
                response_data=payload,
            )
        return True

    async def delete_tag(self, tag: str) -> bool:
        payload = await self._delete("/tags", json_body={"tags": [tag]})
        if not payload.get("result", False):
            raise APIError(f"Failed to delete tag '{tag}'", response_data=payload)
        return True

    def _bookmark_highlights(
        self, payload: dict[str, Any], bookmark_id: int
    ) -> list[Highlight]:
        """Extract validated highlights from a bookmark response payload."""
        if not payload.get("result", False):
            raise APIError(
                f"Failed to load highlights for bookmark {bookmark_id}",
                response_data=payload,
            )
        response = BookmarkResponse.model_validate(payload)
        if response.item is None:
            raise APIError(
                f"Failed to load highlights for bookmark {bookmark_id}",
                response_data=payload,
            )
        highlights: list[Highlight] = []
        for raw in response.item.highlights or []:
            data = dict(raw) if isinstance(raw, dict) else raw
            if isinstance(data, dict):
                data.setdefault("raindropId", bookmark_id)
            highlights.append(Highlight.model_validate(data))
        return highlights

    async def _all_highlights(self) -> list[Highlight]:
        """Page through the account-wide highlights endpoint."""
        highlights: list[Highlight] = []
        page = 0
        per_page = 50
        while True:
            payload = await self._get(
                "/highlights", params={"page": page, "perpage": per_page}
            )
            if not payload.get("result", False):
                raise APIError("Failed to list highlights", response_data=payload)
            response = HighlightsResponse.model_validate(payload)
            highlights.extend(response.items)
            if len(response.items) < per_page:
                break
            page += 1
        return highlights

    async def _resolve_highlight(self, highlight_id: str) -> tuple[Highlight, int]:
        """Find a highlight and the bookmark it belongs to."""
        for highlight in await self._all_highlights():
            if highlight.id == highlight_id:
                if highlight.bookmark_id is None:
                    raise APIError(
                        f"Highlight {highlight_id} has no bookmark reference"
                    )
                return highlight, highlight.bookmark_id
        raise APIError(f"Highlight {highlight_id} not found")

    async def list_highlights(self, bookmark_id: int) -> list[Highlight]:
        """List all highlights for a specific bookmark."""
        payload = await self._get(f"/raindrop/{bookmark_id}")
        return self._bookmark_highlights(payload, bookmark_id)

    async def get_highlight(self, highlight_id: str) -> Highlight:
        """Get a single highlight by its ID."""
        highlight, _ = await self._resolve_highlight(highlight_id)
        return highlight

    async def create_highlight(
        self, bookmark_id: int, data: HighlightCreate
    ) -> Highlight:
        """Create a new highlight for a bookmark."""
        item: dict[str, Any] = {"text": data.text}
        if data.note is not None:
            item["note"] = data.note
        if data.color is not None:
            item["color"] = data.color
        payload = await self._put(
            f"/raindrop/{bookmark_id}",
            json_body={"highlights": [item]},
        )
        highlights = self._bookmark_highlights(payload, bookmark_id)
        if not highlights:
            raise APIError(
                f"Failed to create highlight for bookmark {bookmark_id}",
                response_data=payload,
            )
        matches = [
            highlight
            for highlight in highlights
            if highlight.text == data.text
            and (data.note is None or highlight.note == data.note)
            and (data.color is None or highlight.color == data.color)
        ]
        return matches[-1] if matches else highlights[-1]

    async def update_highlight(
        self, highlight_id: str, data: HighlightUpdate
    ) -> Highlight:
        """Update an existing highlight."""
        _, bookmark_id = await self._resolve_highlight(highlight_id)
        update: dict[str, Any] = {"_id": highlight_id}
        if data.text is not None:
            update["text"] = data.text
        if data.note is not None:
            update["note"] = data.note
        if data.color is not None:
            update["color"] = data.color
        payload = await self._put(
            f"/raindrop/{bookmark_id}",
            json_body={"highlights": [update]},
        )
        for highlight in self._bookmark_highlights(payload, bookmark_id):
            if highlight.id == highlight_id:
                return highlight
        raise APIError(
            f"Highlight {highlight_id} was not returned after update",
            response_data=payload,
        )

    async def delete_highlight(self, highlight_id: str) -> bool:
        """Delete a highlight."""
        _, bookmark_id = await self._resolve_highlight(highlight_id)
        payload = await self._put(
            f"/raindrop/{bookmark_id}",
            json_body={"highlights": [{"_id": highlight_id, "text": ""}]},
        )
        if not payload.get("result", False):
            raise APIError(
                f"Failed to delete highlight {highlight_id}",
                response_data=payload,
            )
        return True

    async def _bookmark_collection_id(self, bookmark_id: int) -> int:
        """Return the collection a bookmark currently lives in."""
        payload = await self._get(f"/raindrop/{bookmark_id}")
        if not payload.get("result", False):
            raise APIError(
                f"Failed to load bookmark {bookmark_id}",
                response_data=payload,
            )
        response = BookmarkResponse.model_validate(payload)
        if response.item is None:
            raise APIError(
                f"Failed to load bookmark {bookmark_id}",
                response_data=payload,
            )
        if response.item.collection_id is not None:
            return response.item.collection_id
        if response.item.collection is not None:
            return response.item.collection.id
        raise APIError(
            f"Bookmark {bookmark_id} has no collection",
            response_data=payload,
        )

    async def _group_bookmark_collections(
        self, bookmark_ids: list[int]
    ) -> tuple[dict[int, list[int]], list[dict[str, Any]]]:
        groups: dict[int, list[int]] = {}
        errors: list[dict[str, Any]] = []
        for bookmark_id in bookmark_ids:
            try:
                collection_id = await self._bookmark_collection_id(bookmark_id)
            except APIError as exc:
                errors.append({"bookmark_id": bookmark_id, "error": str(exc)})
                continue
            groups.setdefault(collection_id, []).append(bookmark_id)
        return groups, errors

    @staticmethod
    def _batch_response(
        bookmark_ids: list[int], success_count: int, errors: list[dict[str, Any]]
    ) -> BatchOperationResponse:
        processed = len(bookmark_ids)
        return BatchOperationResponse(
            result=success_count == processed,
            processed_count=processed,
            success_count=success_count,
            error_count=processed - success_count,
            errors=errors or None,
        )

    async def batch_move_bookmarks(
        self, data: BatchMoveBookmarks
    ) -> BatchOperationResponse:
        """Move multiple bookmarks to a different collection."""
        groups, errors = await self._group_bookmark_collections(data.bookmark_ids)
        modified = 0
        for collection_id, ids in groups.items():
            payload = await self._put(
                f"/raindrops/{collection_id}",
                json_body={"ids": ids, "collection": {"$id": data.collection_id}},
            )
            if not payload.get("result", False):
                raise APIError(
                    f"Failed to move bookmarks {ids} to collection {data.collection_id}",
                    response_data=payload,
                )
            modified += int(payload.get("modified", len(ids)))
        return self._batch_response(data.bookmark_ids, modified, errors)

    async def batch_delete_bookmarks(
        self, data: BatchDeleteBookmarks
    ) -> BatchOperationResponse:
        """Delete multiple bookmarks."""
        groups, errors = await self._group_bookmark_collections(data.bookmark_ids)
        modified = 0
        for collection_id, ids in groups.items():
            payload = await self._delete(
                f"/raindrops/{collection_id}",
                json_body={"ids": ids},
            )
            if not payload.get("result", False):
                raise APIError(
                    f"Failed to delete bookmarks {ids}",
                    response_data=payload,
                )
            modified += int(payload.get("modified", len(ids)))
        return self._batch_response(data.bookmark_ids, modified, errors)

    async def _update_one_bookmark(
        self, bookmark_id: int, body: dict[str, Any]
    ) -> None:
        payload = await self._put(f"/raindrop/{bookmark_id}", json_body=body)
        if not payload.get("result", False):
            raise APIError(
                f"Bookmark {bookmark_id} update failed",
                response_data=payload,
            )

    async def batch_update_bookmarks(
        self, data: BatchUpdateBookmarks
    ) -> BatchOperationResponse:
        """Update multiple bookmarks with the same changes."""
        body = data.model_dump(
            exclude_none=True, exclude={"bookmark_ids", "collection_id"}
        )
        if data.collection_id is not None:
            body["collection"] = {"$id": data.collection_id}
        success = 0
        errors: list[dict[str, Any]] = []
        for bookmark_id in data.bookmark_ids:
            try:
                await self._update_one_bookmark(bookmark_id, body)
                success += 1
            except APIError as exc:
                errors.append({"bookmark_id": bookmark_id, "error": str(exc)})
        return self._batch_response(data.bookmark_ids, success, errors)

    async def _bookmark_tags(self, bookmark_id: int) -> list[str]:
        payload = await self._get(f"/raindrop/{bookmark_id}")
        if not payload.get("result", False):
            raise APIError(
                f"Failed to load bookmark {bookmark_id}",
                response_data=payload,
            )
        response = BookmarkResponse.model_validate(payload)
        if response.item is None:
            raise APIError(
                f"Failed to load bookmark {bookmark_id}",
                response_data=payload,
            )
        return list(response.item.tags)

    async def _set_bookmark_tags(self, bookmark_id: int, tags: list[str]) -> None:
        payload = await self._put(f"/raindrop/{bookmark_id}", json_body={"tags": tags})
        if not payload.get("result", False):
            raise APIError(
                f"Failed to update tags for bookmark {bookmark_id}",
                response_data=payload,
            )

    async def batch_tag_bookmarks(
        self, data: BatchTagBookmarks
    ) -> BatchOperationResponse:
        """Add tags to multiple bookmarks."""
        success = 0
        errors: list[dict[str, Any]] = []
        for bookmark_id in data.bookmark_ids:
            try:
                tags = await self._bookmark_tags(bookmark_id)
                merged = list(dict.fromkeys([*tags, *data.tags]))
                await self._set_bookmark_tags(bookmark_id, merged)
                success += 1
            except APIError as exc:
                errors.append({"bookmark_id": bookmark_id, "error": str(exc)})
        return self._batch_response(data.bookmark_ids, success, errors)

    async def batch_untag_bookmarks(
        self, data: BatchUntagBookmarks
    ) -> BatchOperationResponse:
        """Remove tags from multiple bookmarks."""
        success = 0
        errors: list[dict[str, Any]] = []
        removal = set(data.tags)
        for bookmark_id in data.bookmark_ids:
            try:
                tags = await self._bookmark_tags(bookmark_id)
                remaining = [tag for tag in tags if tag not in removal]
                await self._set_bookmark_tags(bookmark_id, remaining)
                success += 1
            except APIError as exc:
                errors.append({"bookmark_id": bookmark_id, "error": str(exc)})
        return self._batch_response(data.bookmark_ids, success, errors)

    @staticmethod
    def _tag_search_term(tag: str) -> str:
        """Format one tag as a Raindrop search operator."""
        if any(ch.isspace() for ch in tag):
            return f'#"{tag}"'
        return f"#{tag}"

    @staticmethod
    def _favorite_filter(
        filter_params: BookmarkFilter,
    ) -> tuple[list[str], list[str]]:
        """Return favorite/important search terms and applied labels."""
        favorite = (
            filter_params.important
            if filter_params.important is not None
            else filter_params.favorite
        )
        if favorite is None:
            return [], []
        name = "important" if filter_params.important is not None else "favorite"
        term = "❤️" if favorite else "-❤️"
        return [term], [name]

    @classmethod
    def _filter_search_parts(
        cls, filter_params: BookmarkFilter
    ) -> tuple[list[str], list[str]]:
        """Build the search query parts and their applied-filter labels."""
        parts: list[str] = []
        applied: list[str] = []
        if filter_params.search:
            parts.append(filter_params.search)
            applied.append("search")
        if filter_params.tags:
            parts.extend(cls._tag_search_term(tag) for tag in filter_params.tags)
            applied.append("tags")
        if filter_params.created_after:
            parts.append(f"created:>{filter_params.created_after}")
            applied.append("created_after")
        if filter_params.created_before:
            parts.append(f"created:<{filter_params.created_before}")
            applied.append("created_before")
        if filter_params.domain:
            parts.append(f"domain:{filter_params.domain}")
            applied.append("domain")
        favorite_parts, favorite_applied = cls._favorite_filter(filter_params)
        parts.extend(favorite_parts)
        applied.extend(favorite_applied)
        if filter_params.has_note is not None:
            applied.append("has_note")
        if filter_params.collection_id is not None:
            applied.append("collection_id")
        return parts, applied

    @classmethod
    def _filter_search_params(
        cls, filter_params: BookmarkFilter
    ) -> tuple[dict[str, Any], list[str]]:
        """Translate structured bookmark filters into Raindrop search params."""
        parts, applied = cls._filter_search_parts(filter_params)
        params: dict[str, Any] = {
            "page": filter_params.page if filter_params.page is not None else 0,
            "perpage": (
                filter_params.per_page if filter_params.per_page is not None else 50
            ),
        }
        if parts:
            params["search"] = " ".join(parts)
        if filter_params.sort:
            params["sort"] = filter_params.sort
        return params, applied

    async def _filtered_bookmarks(
        self, collection_id: int, filter_params: BookmarkFilter
    ) -> FilteredBookmarksResponse:
        params, applied = self._filter_search_params(filter_params)
        payload = await self._get(f"/raindrops/{collection_id}", params=params)
        if not payload.get("result", False):
            raise APIError(
                f"Failed to apply filters in collection {collection_id}: {params}",
                response_data=payload,
            )
        response = BookmarksResponse.model_validate(payload)
        items = response.items
        if filter_params.has_note is not None:
            items = [
                item for item in items if bool(item.note) == filter_params.has_note
            ]
        total = response.count if response.count is not None else len(items)
        return FilteredBookmarksResponse(
            result=True,
            items=[item.model_dump(by_alias=True, exclude_none=True) for item in items],
            count=len(items),
            total=total,
            page=params["page"],
            per_page=params["perpage"],
            filters_applied=applied,
        )

    async def apply_filters(
        self, filter_params: BookmarkFilter
    ) -> FilteredBookmarksResponse:
        """Apply filters to search and organize bookmarks."""
        collection_id = (
            filter_params.collection_id
            if filter_params.collection_id is not None
            else 0
        )
        return await self._filtered_bookmarks(collection_id, filter_params)

    async def get_filtered_bookmarks_by_collection(
        self, collection_id: int, filter_params: BookmarkFilter
    ) -> FilteredBookmarksResponse:
        """Apply filters to bookmarks within a specific collection."""
        return await self._filtered_bookmarks(collection_id, filter_params)

    @staticmethod
    def _parse_import_content(
        content: str, import_format: str, source: str
    ) -> list[dict[str, Any]]:
        """Parse an exported bookmark file into create-bookmark payloads."""
        fmt = import_format.lower()
        if fmt == "json":
            try:
                data = json_lib.loads(content)
            except json_lib.JSONDecodeError as exc:
                raise APIError(f"Invalid JSON import content: {exc}") from exc
            if isinstance(data, dict):
                data = data.get("items") or data.get("bookmarks") or []
            if not isinstance(data, list):
                raise APIError("JSON import content must be a list of bookmarks")
            return [item for item in data if isinstance(item, dict)]
        if fmt in {"netscape", "html"}:
            items: list[dict[str, Any]] = []
            pattern = re.compile(
                r'<a\s+[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                flags=re.IGNORECASE | re.DOTALL,
            )
            for match in pattern.finditer(content):
                link = html_lib.unescape(match.group(1)).strip()
                title = re.sub(r"<[^>]+>", "", match.group(2))
                item: dict[str, Any] = {"link": link}
                clean_title = html_lib.unescape(title).strip()
                if clean_title:
                    item["title"] = clean_title
                items.append(item)
            return items
        raise APIError(
            f"Unsupported import format {import_format!r}; "
            "use 'json', 'netscape', or 'html'"
        )

    async def _create_many_bookmarks(
        self, items: list[dict[str, Any]], collection_id: int | None
    ) -> ImportResult:
        normalized: list[dict[str, Any]] = []
        for item in items:
            entry = item.copy()
            if collection_id is not None and "collection" not in entry:
                entry["collection"] = {"$id": collection_id}
            normalized.append(entry)
        imported = 0
        errors: list[dict[str, Any]] = []
        for index in range(0, len(normalized), 100):
            chunk = normalized[index : index + 100]
            payload = await self._post("/raindrops", json_body={"items": chunk})
            if not payload.get("result", False):
                errors.append({"chunk": index // 100, "error": "Import failed"})
                continue
            imported += len(payload.get("items", chunk))
        if not imported and errors:
            raise APIError(
                "Failed to import bookmarks", response_data={"errors": errors}
            )
        return ImportResult(
            result=not errors,
            imported_count=imported,
            skipped_count=len(normalized) - imported,
            errors=errors,
            collection_id=collection_id,
        )

    async def import_bookmarks(
        self, import_source: ImportSource, collection_id: int | None = None
    ) -> ImportResult:
        """Import bookmarks into Raindrop.io by creating them through the API."""
        if import_source.items:
            return await self._create_many_bookmarks(import_source.items, collection_id)
        if import_source.content:
            items = self._parse_import_content(
                import_source.content, import_source.format, import_source.source
            )
            if not items:
                raise APIError("No bookmarks found in import content")
            return await self._create_many_bookmarks(items, collection_id)
        raise APIError(
            "import_bookmarks requires 'items' or 'content' in the import payload"
        )

    async def export_bookmarks(
        self, export_format: ExportFormat, collection_id: int | None = None
    ) -> str:
        """Export bookmarks from Raindrop.io in a specified format."""
        fmt_map = {"netscape": "html", "html": "html", "csv": "csv"}
        fmt = fmt_map.get(export_format.format.lower())
        if fmt is None:
            raise APIError(
                f"Unsupported export format {export_format.format!r}; "
                "Raindrop's API supports 'html' (Netscape) and 'csv'"
            )
        collection = collection_id if collection_id is not None else 0
        response = await self.request("GET", f"/raindrops/{collection}/export.{fmt}")
        return response.text


__all__ = ["PaginatedBookmarks", "RaindropClient"]
