import logging
import sys

from django.core.management.base import BaseCommand, CommandError

from services.google_books_importer import GoogleBooksImporter


logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Import books from Google Books API for load testing."
    _progress_active = False

    def add_arguments(self, parser):
        parser.add_argument(
            "--query",
            default="fantasy",
            help='Google Books search query, for example: --query="fantasy"',
        )
        parser.add_argument(
            "--pages",
            type=int,
            default=1,
            help="Number of Google Books result pages to fetch.",
        )
        parser.add_argument(
            "--max-books",
            type=int,
            default=None,
            help="Maximum number of books to process.",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=100,
            help="Database bulk_create/bulk_update batch size.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Fetch and map books without saving them to the database.",
        )

    def handle(self, *args, **options):
        query = options["query"]
        pages = options["pages"]
        max_books = options["max_books"]
        batch_size = options["batch_size"]
        dry_run = options["dry_run"]

        if pages <= 0:
            raise CommandError("--pages must be greater than 0")
        if max_books is not None and max_books <= 0:
            raise CommandError("--max-books must be greater than 0")
        if batch_size <= 0:
            raise CommandError("--batch-size must be greater than 0")

        self.stdout.write(
            self.style.NOTICE(
                f"Importing Google Books: query={query!r}, pages={pages}, "
                f"max_books={max_books or 'unlimited'}, batch_size={batch_size}, dry_run={dry_run}"
            )
        )

        try:
            importer = GoogleBooksImporter(
                batch_size=batch_size,
                dry_run=dry_run,
                progress_callback=self.render_progress,
            )
            stats = importer.import_books(
                query=query,
                pages=pages,
                max_books=max_books,
            )
        except Exception as exc:
            logger.exception("import_books.command_failed")
            raise CommandError(str(exc)) from exc

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Import finished"))
        self.stdout.write(f"Fetched:  {stats.fetched}")
        self.stdout.write(f"Created:  {stats.imported}")
        self.stdout.write(f"Updated:  {stats.updated}")
        self.stdout.write(f"Skipped:  {stats.skipped}")
        self.stdout.write(f"Errors:   {stats.errors}")

    def render_progress(self, stats):
        message = (
            f"\rFetched: {stats.fetched} | "
            f"Created: {stats.imported} | "
            f"Updated: {stats.updated} | "
            f"Skipped: {stats.skipped} | "
            f"Errors: {stats.errors}"
        )
        self.stdout.write(message, ending="")
        self._progress_active = True
        self.stdout.flush()
        sys.stdout.flush()
