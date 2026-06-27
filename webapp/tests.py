from django.test import TestCase
from django.urls import reverse
from django.core.files.base import ContentFile
from io import BytesIO
import zipfile

from .models import Book, Category, ExchangeProposal, User


class ExchangeBookAvailabilityTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="owner",
            email="owner@example.com",
            password="pass12345",
        )
        self.sender = User.objects.create_user(
            username="sender",
            email="sender@example.com",
            password="pass12345",
        )
        self.other_sender = User.objects.create_user(
            username="other",
            email="other@example.com",
            password="pass12345",
        )
        self.requested_book = Book.objects.create(
            title="Requested Book",
            author="Author One",
            owner=self.owner,
        )
        self.offered_book = Book.objects.create(
            title="Offered Book",
            author="Author Two",
            owner=self.sender,
        )
        self.other_book = Book.objects.create(
            title="Other Offer",
            author="Author Three",
            owner=self.other_sender,
        )

    def create_proposal(self, user, requested_book, offered_book=None):
        self.client.force_login(user)
        data = {}
        if offered_book:
            data["offered_book"] = offered_book.id
        return self.client.post(
            reverse("webapp:create_proposal", args=[requested_book.id]),
            data=data,
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

    def test_create_proposal_reserves_requested_and_offered_books(self):
        response = self.create_proposal(
            self.sender,
            self.requested_book,
            self.offered_book,
        )

        self.assertEqual(response.status_code, 200)
        self.requested_book.refresh_from_db()
        self.offered_book.refresh_from_db()
        self.assertEqual(self.requested_book.status, "reserved")
        self.assertEqual(self.offered_book.status, "reserved")

    def test_exchange_proposal_requires_offered_book(self):
        self.client.force_login(self.sender)

        response = self.client.post(
            reverse("webapp:create_proposal", args=[self.requested_book.id]),
            data={"proposal_type": "exchange"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(ExchangeProposal.objects.count(), 0)
        self.requested_book.refresh_from_db()
        self.assertEqual(self.requested_book.status, "available")

    def test_loan_proposal_type_is_rejected(self):
        self.client.force_login(self.sender)

        response = self.client.post(
            reverse("webapp:create_proposal", args=[self.requested_book.id]),
            data={"proposal_type": "loan"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(ExchangeProposal.objects.count(), 0)

    def test_active_proposal_blocks_same_book_in_another_exchange(self):
        self.create_proposal(self.sender, self.requested_book, self.offered_book)

        response = self.create_proposal(
            self.other_sender,
            self.requested_book,
            self.other_book,
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(ExchangeProposal.objects.count(), 1)

    def test_reject_releases_reserved_books(self):
        self.create_proposal(self.sender, self.requested_book, self.offered_book)
        proposal = ExchangeProposal.objects.get()

        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("webapp:reject_proposal", args=[proposal.id]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 302)
        self.requested_book.refresh_from_db()
        self.offered_book.refresh_from_db()
        self.assertEqual(self.requested_book.status, "available")
        self.assertEqual(self.offered_book.status, "available")

    def test_complete_releases_books_for_new_owners(self):
        self.create_proposal(self.sender, self.requested_book, self.offered_book)
        proposal = ExchangeProposal.objects.get()

        self.client.force_login(self.owner)
        self.client.post(reverse("webapp:accept_proposal", args=[proposal.id]))
        proposal.refresh_from_db()
        response = self.client.post(reverse("webapp:complete_exchange", args=[proposal.id]))

        self.assertEqual(response.status_code, 302)
        self.requested_book.refresh_from_db()
        self.offered_book.refresh_from_db()
        self.assertEqual(self.requested_book.status, "available")
        self.assertEqual(self.offered_book.status, "available")
        self.assertEqual(self.requested_book.owner, self.sender)
        self.assertEqual(self.offered_book.owner, self.owner)


class ProfilePageTests(TestCase):
    def test_profile_renders_exchange_books_without_cover_images(self):
        owner = User.objects.create_user(
            username="profile_owner",
            email="profile_owner@example.com",
            password="pass12345",
        )
        sender = User.objects.create_user(
            username="profile_sender",
            email="profile_sender@example.com",
            password="pass12345",
        )
        requested_book = Book.objects.create(
            title="Requested Without Cover",
            author="Author One",
            owner=owner,
        )
        offered_book = Book.objects.create(
            title="Offered Without Cover",
            author="Author Two",
            owner=sender,
        )
        ExchangeProposal.objects.create(
            sender=sender,
            receiver=owner,
            requested_book=requested_book,
            offered_book=offered_book,
        )

        self.client.force_login(owner)
        response = self.client.get(reverse("webapp:my_profile"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "img/book-placeholder.jpg")
        self.assertContains(response, "Requested Without Cover")
        self.assertContains(response, "Offered Without Cover")

    def test_profile_books_tab_is_paginated(self):
        user = User.objects.create_user(
            username="paginated_profile",
            email="paginated_profile@example.com",
            password="pass12345",
        )
        for index in range(7):
            Book.objects.create(
                title=f"Profile Book {index}",
                author="Author",
                owner=user,
            )

        self.client.force_login(user)
        response = self.client.get(reverse("webapp:my_profile"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Страница 1 из 2")
        self.assertContains(response, 'books_page=2')
        self.assertContains(response, '<span class="bt-stat-value">7</span>', html=True)

        response = self.client.get(
            reverse("webapp:my_profile"),
            {"tab": "books", "books_page": "2"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Страница 2 из 2")
        self.assertContains(response, 'books_page=1')


class ProfileBookDeleteTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="delete_owner",
            email="delete_owner@example.com",
            password="pass12345",
        )
        self.other = User.objects.create_user(
            username="delete_other",
            email="delete_other@example.com",
            password="pass12345",
        )
        self.book = Book.objects.create(
            title="Book To Delete",
            author="Author",
            owner=self.owner,
        )

    def test_owner_can_soft_delete_book_from_profile(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse("webapp:book_delete", args=[self.book.id]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 200)
        self.book.refresh_from_db()
        self.assertFalse(self.book.is_active)

        profile_response = self.client.get(reverse("webapp:my_profile"))
        self.assertNotContains(profile_response, f'data-book="{self.book.id}"')
        self.assertContains(profile_response, "Удалена")

    def test_active_exchange_blocks_book_delete(self):
        ExchangeProposal.objects.create(
            sender=self.other,
            receiver=self.owner,
            requested_book=self.book,
            status="pending",
        )
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse("webapp:book_delete", args=[self.book.id]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 400)
        self.book.refresh_from_db()
        self.assertTrue(self.book.is_active)


class HomePageFilterStateTests(TestCase):
    def test_home_preserves_active_tab_search_and_filters(self):
        user = User.objects.create_user(
            username="home_user",
            email="home_user@example.com",
            password="pass12345",
        )
        category = Category.objects.create(name="Fiction", slug="fiction")
        self.client.force_login(user)

        response = self.client.get(
            reverse("webapp:home"),
            {
                "tab": "recent-added",
                "q": "book",
                "category": str(category.id),
                "condition": "3",
                "transfer_type": "exchange",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="tab" value="recent-added"')
        self.assertContains(response, "?tab=recomendation&q=book")
        self.assertContains(response, "?tab=recent-added&q=book")
        self.assertContains(response, 'data-cat="recent-added">')
        self.assertContains(response, f'value="{category.id}" selected')
        self.assertContains(response, 'value="3" selected')
        self.assertContains(response, 'value="exchange" selected')

    def test_home_book_card_uses_book_description(self):
        user = User.objects.create_user(
            username="description_user",
            email="description_user@example.com",
            password="pass12345",
        )
        Book.objects.create(
            title="Description Book",
            author="Author",
            owner=user,
            description="Visible card description",
            condition_description="",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("webapp:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Visible card description")


class BookReaderAccessTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="reader_owner",
            email="reader_owner@example.com",
            password="pass12345",
        )
        self.other = User.objects.create_user(
            username="reader_other",
            email="reader_other@example.com",
            password="pass12345",
        )
        self.book = Book.objects.create(
            title="Readable Book",
            author="Author",
            owner=self.owner,
        )
        self.book.book_file.save(
            "readable.txt",
            ContentFile(("Owner text. " * 700).encode("utf-8")),
            save=True,
        )

    def tearDown(self):
        if self.book.book_file:
            self.book.book_file.delete(save=False)

    def test_owner_sees_full_read_label(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("webapp:book_detail", args=[self.book.id]))

        self.assertContains(response, "Читать полностью")

    def test_non_owner_sees_demo_label(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse("webapp:book_detail", args=[self.book.id]))

        self.assertContains(response, "Читать демо")

    def test_non_owner_reader_gets_demo_without_file_url(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse("webapp:book_read", args=[self.book.id]))

        self.assertContains(response, "демо-версия")
        self.assertContains(response, "Это демо-фрагмент")
        self.assertNotContains(response, self.book.book_file.url)

    def test_owner_reader_gets_full_file_url(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("webapp:book_read", args=[self.book.id]))

        self.assertContains(response, self.book.book_file.url)

    def test_epub_owner_reader_renders_server_side_content(self):
        self.book.book_file.delete(save=False)
        self.book.book_file.save(
            "demo.epub",
            ContentFile(self._build_epub()),
            save=True,
        )
        self.client.force_login(self.owner)

        response = self.client.get(reverse("webapp:book_read", args=[self.book.id]))

        self.assertContains(response, "reader-mode-epub")
        self.assertContains(response, "epub.min.js")
        self.assertContains(response, self.book.book_file.url)
        self.assertNotContains(response, "Chapter One Full Text")

    def test_epub_non_owner_demo_skips_gutenberg_header(self):
        self.book.book_file.delete(save=False)
        self.book.book_file.save(
            "demo.epub",
            ContentFile(self._build_epub()),
            save=True,
        )
        self.client.force_login(self.other)

        response = self.client.get(reverse("webapp:book_read", args=[self.book.id]))

        self.assertContains(response, "Chapter One Full Text")
        self.assertNotContains(response, "Project Gutenberg header")

    def test_fb2_owner_reader_renders_full_book(self):
        self.book.book_file.delete(save=False)
        self.book.book_file.save(
            "demo.fb2",
            ContentFile(self._build_fb2().encode("utf-8")),
            save=True,
        )
        self.client.force_login(self.owner)

        response = self.client.get(reverse("webapp:book_read", args=[self.book.id]))

        self.assertContains(response, "reader-mode-text")
        self.assertContains(response, "FB2 Chapter")
        self.assertContains(response, "Full FB2 paragraph")

    def test_fb2_zip_non_owner_reader_gets_demo(self):
        self.book.book_file.delete(save=False)
        self.book.book_file.save(
            "demo.fb2.zip",
            ContentFile(self._build_fb2_zip()),
            save=True,
        )
        self.client.force_login(self.other)

        response = self.client.get(reverse("webapp:book_read", args=[self.book.id]))

        self.assertContains(response, "FB2 Chapter")
        self.assertContains(response, "Full FB2 paragraph")
        self.assertNotContains(response, self.book.book_file.url)

    def _build_epub(self):
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(
                "META-INF/container.xml",
                """<?xml version="1.0"?>
                <container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
                  <rootfiles>
                    <rootfile full-path="OPS/content.opf" media-type="application/oebps-package+xml"/>
                  </rootfiles>
                </container>""",
            )
            archive.writestr(
                "OPS/content.opf",
                """<?xml version="1.0"?>
                <package xmlns="http://www.idpf.org/2007/opf">
                  <manifest>
                    <item id="chapter1" href="chapter1.xhtml" media-type="application/xhtml+xml"/>
                  </manifest>
                  <spine>
                    <itemref idref="chapter1"/>
                  </spine>
                </package>""",
            )
            archive.writestr(
                "OPS/chapter1.xhtml",
                """<html xmlns="http://www.w3.org/1999/xhtml"><body>
                <p>Project Gutenberg header</p>
                <p>*** START OF THE PROJECT GUTENBERG EBOOK TEST BOOK ***</p>
                <h1>Chapter One Full Text</h1>
                <p>The actual readable chapter starts here.</p>
                </body></html>""",
            )
        return buffer.getvalue()

    def _build_fb2(self):
        long_text = " ".join(["Full FB2 paragraph"] * 450)
        return f"""<?xml version="1.0" encoding="utf-8"?>
        <FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0">
          <body>
            <section>
              <title><p>FB2 Chapter</p></title>
              <p>{long_text}</p>
            </section>
          </body>
        </FictionBook>"""

    def _build_fb2_zip(self):
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("book.fb2", self._build_fb2())
        return buffer.getvalue()
