from django.core.management.base import BaseCommand
from django.db.models import Q

from webapp.models import Book, ExchangeProposal


ACTIVE_EXCHANGE_STATUSES = ["pending", "accepted"]


class Command(BaseCommand):
    help = "Sync reserved/available book statuses with active exchange proposals."

    def handle(self, *args, **options):
        active_book_ids = set(
            ExchangeProposal.objects.filter(status__in=ACTIVE_EXCHANGE_STATUSES)
            .filter(Q(requested_book__isnull=False) | Q(offered_book__isnull=False))
            .values_list("requested_book_id", flat=True)
        )
        active_book_ids.update(
            ExchangeProposal.objects.filter(status__in=ACTIVE_EXCHANGE_STATUSES)
            .filter(offered_book__isnull=False)
            .values_list("offered_book_id", flat=True)
        )
        active_book_ids.discard(None)

        reserved_count = Book.objects.filter(
            id__in=active_book_ids,
            status="available",
        ).update(status="reserved")
        released_count = Book.objects.filter(status="reserved").exclude(
            id__in=active_book_ids
        ).update(status="available")

        self.stdout.write(
            self.style.SUCCESS(
                f"Reserved {reserved_count} book(s), released {released_count} book(s)."
            )
        )
