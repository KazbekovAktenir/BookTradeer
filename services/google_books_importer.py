import logging
import random
import time
from dataclasses import dataclass
from datetime import date
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils.text import slugify

from utils.rate_limiter import RateLimiter
from webapp.models import Book, Category, User


logger = logging.getLogger(__name__)


@dataclass
class ImportStats:
    imported: int = 0
    updated: int = 0
    skipped: int = 0
    errors: int = 0
    fetched: int = 0

    def as_dict(self):
        return {
            "imported": self.imported,
            "updated": self.updated,
            "skipped": self.skipped,
            "errors": self.errors,
            "fetched": self.fetched,
        }


class GoogleBooksImporter:
    API_URL = "https://www.googleapis.com/books/v1/volumes"
    GOOGLE_MAX_RESULTS = 40
    RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(
        self,
        api_key=None,
        batch_size=100,
        timeout=15,
        max_retries=4,
        rate_limiter=None,
        dry_run=False,
        progress_callback=None,
    ):
        self.api_key = api_key or getattr(settings, "GOOGLE_BOOKS_API_KEY", "")
        self.batch_size = max(1, int(batch_size))
        self.timeout = timeout
        self.max_retries = max_retries
        self.rate_limiter = rate_limiter or RateLimiter(
            max_calls=getattr(settings, "GOOGLE_BOOKS_RATE_LIMIT", 8),
            period=1.0,
        )
        self.dry_run = dry_run
        self.progress_callback = progress_callback
        self.stats = ImportStats()
        self.book_fields = {field.name for field in Book._meta.get_fields()}
        self.owner_ids = list(
            User.objects.filter(is_active=True).values_list("id", flat=True)
        )
        self._owner_index = 0
        self._seen_keys = set()

        if not self.api_key:
            raise ValueError("GOOGLE_BOOKS_API_KEY is not configured")
        if not self.owner_ids:
            raise ValueError("No active users found. Create users before importing books.")

    def import_books(self, query, pages=1, max_books=None):
        normalized_query = (query or "").strip()
        if not normalized_query:
            raise ValueError("--query must not be empty")

        buffer = []
        for page in range(max(1, int(pages))):
            if max_books is not None and self.stats.fetched >= max_books:
                break

            remaining = None if max_books is None else max_books - self.stats.fetched
            page_size = min(self.GOOGLE_MAX_RESULTS, remaining or self.GOOGLE_MAX_RESULTS)
            if page_size <= 0:
                break

            items = self.fetch_page(normalized_query, page, page_size)
            if not items:
                logger.info("google_books.empty_page", extra={"page": page, "query": normalized_query})
                break

            for item in items:
                if max_books is not None and self.stats.fetched >= max_books:
                    break
                self.stats.fetched += 1
                mapped = self.map_volume(item)
                if mapped:
                    dedupe_key = self._dedupe_key(mapped)
                    if dedupe_key in self._seen_keys:
                        self.stats.skipped += 1
                        continue
                    self._seen_keys.add(dedupe_key)
                    buffer.append(mapped)
                else:
                    self.stats.skipped += 1

                if len(buffer) >= self.batch_size:
                    self.flush(buffer)
                    buffer.clear()

                self._progress()

        if buffer:
            self.flush(buffer)
            buffer.clear()
            self._progress()

        logger.info("google_books.import_finished", extra=self.stats.as_dict())
        return self.stats

    def fetch_page(self, query, page, page_size):
        params = {
            "q": query,
            "startIndex": page * self.GOOGLE_MAX_RESULTS,
            "maxResults": page_size,
            "key": self.api_key,
            "printType": "books",
            "projection": "full",
        }
        payload = self._request_with_retry(params)
        return payload.get("items", [])

    def _request_with_retry(self, params):
        try:
            import requests
        except ImportError as exc:
            raise RuntimeError(
                "The 'requests' package is required for Google Books import. "
                "Install project requirements before running import_books."
            ) from exc

        last_error = None
        for attempt in range(self.max_retries + 1):
            self.rate_limiter.wait()
            try:
                response = requests.get(self.API_URL, params=params, timeout=self.timeout)
                if response.status_code in self.RETRYABLE_STATUS_CODES:
                    raise requests.HTTPError(
                        f"Retryable Google Books response: {response.status_code}",
                        response=response,
                    )
                response.raise_for_status()
                return response.json()
            except (requests.Timeout, requests.ConnectionError, requests.HTTPError) as exc:
                last_error = exc
                status_code = getattr(getattr(exc, "response", None), "status_code", None)
                if status_code and status_code not in self.RETRYABLE_STATUS_CODES:
                    logger.exception(
                        "google_books.non_retryable_http_error",
                        extra={"status_code": status_code},
                    )
                    raise
                if attempt >= self.max_retries:
                    break
                sleep_for = self._backoff_seconds(attempt)
                logger.warning(
                    "google_books.retry",
                    extra={
                        "attempt": attempt + 1,
                        "sleep_for": sleep_for,
                        "status_code": status_code,
                        "error": str(exc),
                    },
                )
                time.sleep(sleep_for)
            except ValueError as exc:
                logger.exception("google_books.invalid_json", extra={"error": str(exc)})
                raise

        self.stats.errors += 1
        logger.exception("google_books.request_failed", extra={"error": str(last_error)})
        raise last_error

    def _backoff_seconds(self, attempt):
        return min(60, (2 ** attempt) + random.uniform(0, 0.5))

    def map_volume(self, volume):
        volume_info = volume.get("volumeInfo") or {}
        google_id = self._clean(volume.get("id"))
        title = self._clean(volume_info.get("title"))
        authors = self._normalize_authors(volume_info.get("authors"))

        if not title or not authors:
            logger.debug(
                "google_books.skip_missing_required",
                extra={"google_id": google_id, "title": title, "authors": authors},
            )
            return None

        categories = self._normalize_list(volume_info.get("categories"))
        image_links = volume_info.get("imageLinks") or {}
        published_date = self._parse_published_date(volume_info.get("publishedDate"))

        return {
            "google_id": google_id,
            "title": title[:255],
            "author": authors[:255],
            "description": self._clean(volume_info.get("description")),
            "categories": categories,
            "rating": self._to_float(volume_info.get("averageRating")),
            "cover_url": image_links.get("thumbnail") or image_links.get("smallThumbnail") or "",
            "page_count": self._to_int(volume_info.get("pageCount")),
            "published_date": published_date,
            "language": self._clean(volume_info.get("language")),
        }

    def flush(self, mapped_books):
        if self.dry_run:
            self.stats.imported += len(mapped_books)
            logger.info("google_books.dry_run_flush", extra={"count": len(mapped_books)})
            return

        existing = self._load_existing(mapped_books)
        to_create = []
        to_update = []

        for item in mapped_books:
            key = self._dedupe_key(item)
            book = existing.get(key)
            if book:
                self._apply_to_book(book, item, is_new=False)
                to_update.append(book)
            else:
                book = Book(owner_id=self._next_owner_id())
                self._apply_to_book(book, item, is_new=True)
                to_create.append(book)

        update_fields = self._update_fields()
        with transaction.atomic():
            if to_create:
                Book.objects.bulk_create(to_create, batch_size=self.batch_size)
                self.stats.imported += len(to_create)
            if to_update and update_fields:
                Book.objects.bulk_update(to_update, update_fields, batch_size=self.batch_size)
                self.stats.updated += len(to_update)

        logger.info(
            "google_books.batch_saved",
            extra={"books_created": len(to_create), "books_updated": len(to_update)},
        )

    def _load_existing(self, items):
        if "external_id" in self.book_fields:
            ids = [item["google_id"] for item in items if item.get("google_id")]
            books = Book.objects.filter(external_id__in=ids) if ids else Book.objects.none()
            return {book.external_id: book for book in books}

        query = Q()
        keys = set()
        for item in items:
            key = self._title_author_key(item)
            if key in keys:
                continue
            keys.add(key)
            query |= Q(title=item["title"], author=item["author"])

        if not query:
            return {}
        return {self._title_author_key({"title": book.title, "author": book.author}): book for book in Book.objects.filter(query)}

    def _dedupe_key(self, item):
        if "external_id" in self.book_fields and item.get("google_id"):
            return item["google_id"]
        return self._title_author_key(item)

    def _title_author_key(self, item):
        return (item["title"].strip().lower(), item["author"].strip().lower())

    def _apply_to_book(self, book, item, is_new):
        self._set_if_exists(book, "title", item["title"])
        self._set_if_exists(book, "author", item["author"])
        self._set_if_exists(book, "description", item.get("description", ""))
        self._set_if_exists(book, "external_id", item.get("google_id"))
        self._set_if_exists(book, "cover_url", item.get("cover_url", ""))
        self._set_if_exists(book, "rating", item.get("rating"))
        self._set_if_exists(book, "language", item.get("language", ""))
        self._set_if_exists(book, "page_count", item.get("page_count"))
        self._set_if_exists(book, "pages", item.get("page_count"))
        self._set_if_exists(book, "published_date", item.get("published_date"))

        published_year = item["published_date"].year if item.get("published_date") else None
        self._set_if_exists(book, "year_published", published_year)

        if "categories" in self.book_fields:
            self._set_if_exists(book, "categories", ", ".join(item.get("categories", [])))
        if "category" in self.book_fields:
            book.category = self._get_or_create_category(item.get("categories"))

        if is_new:
            self._set_if_exists(book, "condition", 3)
            self._set_if_exists(book, "status", "available")
            self._set_if_exists(book, "transfer_type", "exchange")
            self._set_if_exists(book, "is_active", True)

    def _set_if_exists(self, book, field_name, value):
        if field_name in self.book_fields and value is not None:
            setattr(book, field_name, value)

    def _update_fields(self):
        candidates = [
            "title",
            "author",
            "description",
            "external_id",
            "cover_url",
            "rating",
            "language",
            "page_count",
            "pages",
            "published_date",
            "year_published",
            "categories",
            "category",
            "condition",
            "status",
            "transfer_type",
            "is_active",
        ]
        return [field for field in candidates if field in self.book_fields]

    def _get_or_create_category(self, categories):
        if not categories:
            return None
        name = categories[0][:100]
        category = Category.objects.filter(name=name).first()
        if category:
            return category

        base_slug = slugify(name)[:45] or "google-books"
        slug = base_slug
        suffix = 1
        while Category.objects.filter(slug=slug).exists():
            suffix += 1
            slug = f"{base_slug}-{suffix}"[:50]
        return Category.objects.create(name=name, slug=slug)

    def _next_owner_id(self):
        owner_id = self.owner_ids[self._owner_index % len(self.owner_ids)]
        self._owner_index += 1
        return owner_id

    def _progress(self):
        if self.progress_callback:
            self.progress_callback(self.stats)

    @staticmethod
    def _clean(value):
        return str(value).strip() if value is not None else ""

    @staticmethod
    def _normalize_authors(authors):
        if isinstance(authors, list):
            return ", ".join(str(author).strip() for author in authors if str(author).strip())
        return str(authors).strip() if authors else ""

    @staticmethod
    def _normalize_list(value):
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if value:
            return [str(value).strip()]
        return []

    @staticmethod
    def _to_int(value):
        try:
            return int(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _to_float(value):
        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _parse_published_date(value):
        if not value:
            return None
        parts = str(value).split("-")
        try:
            year = int(parts[0])
            month = int(parts[1]) if len(parts) > 1 else 1
            day = int(parts[2]) if len(parts) > 2 else 1
            return date(year, month, day)
        except (TypeError, ValueError):
            return None
