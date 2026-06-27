import json
import html
import os
import posixpath
import re
import zipfile
from urllib.parse import quote
import xml.etree.ElementTree as ET

from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate, logout
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.views import View
from django.views.generic import DetailView
from django.db import models
from django.db import transaction
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from .forms import CustomUserCreationForm, ProfileUpdateForm, BookForm
from .models import (
    Book,
    BookHistory,
    BookPhoto,
    Category,
    Tag,
    ExchangeProposal,
    User,
    Review,
    ChatMessage,
    Favorite,
)
from .serializers import (
    NearbyUserSerializer,
    UserMapPointSerializer,
)
from .utils import get_distance


def index(request):
    return redirect("webapp:home")


@login_required
def map_view(request):
    return render(request, "map.html")


def _objects_with_coordinates(queryset):
    return queryset.filter(latitude__isnull=False, longitude__isnull=False)


def _parse_float(value, field_name, min_value=None, max_value=None):
    if value in (None, ""):
        raise ValueError(f"{field_name} is required")
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a number") from exc

    if min_value is not None and parsed < min_value:
        raise ValueError(f"{field_name} must be >= {min_value}")
    if max_value is not None and parsed > max_value:
        raise ValueError(f"{field_name} must be <= {max_value}")
    return parsed


@require_http_methods(["GET"])
@login_required
def map_points_api(request):
    users = _objects_with_coordinates(User.objects.filter(is_active=True))

    return JsonResponse(
        {
            "users": UserMapPointSerializer(users, many=True).data,
        }
    )


@require_http_methods(["GET"])
@login_required
def nearby_search_api(request):
    try:
        lat = _parse_float(request.GET.get("lat"), "lat", -90, 90)
        lng = _parse_float(request.GET.get("lng"), "lng", -180, 180)
        radius = _parse_float(request.GET.get("radius"), "radius", 0)
    except ValueError as exc:
        return JsonResponse({"detail": str(exc)}, status=400)

    # Plain Django distance filtering keeps the feature database-agnostic.
    # If the project moves to PostGIS later, this loop can become a geo query.
    users, user_distances = [], {}
    for user in _objects_with_coordinates(User.objects.filter(is_active=True)):
        distance = round(get_distance(lat, lng, user.latitude, user.longitude), 3)
        if distance <= radius:
            users.append(user)
            user_distances[user.id] = distance

    return JsonResponse(
        {
            "users": NearbyUserSerializer(
                users, many=True, context={"distances": user_distances}
            ).data,
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@login_required
def update_location_api(request):
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        payload = request.POST

    try:
        lat = _parse_float(payload.get("lat"), "lat", -90, 90)
        lng = _parse_float(payload.get("lng"), "lng", -180, 180)
    except ValueError as exc:
        return JsonResponse({"detail": str(exc)}, status=400)

    # GPS updates are scoped to the authenticated user from the current session.
    request.user.latitude = lat
    request.user.longitude = lng
    request.user.save(update_fields=["latitude", "longitude"])

    return JsonResponse({"status": "success", "lat": lat, "lng": lng})


EVENT_TYPE = {
    "create_event": "exchange_created",
    "accept_event": "exchange_status_changed",
    "reject_event": "exchange_status_changed",
    "complete_event": "exchange_status_changed",
}

ACTIVE_EXCHANGE_STATUSES = ["pending", "accepted"]


def book_has_active_exchange(book, exclude_proposal_id=None):
    query = ExchangeProposal.objects.filter(
        models.Q(requested_book=book) | models.Q(offered_book=book),
        status__in=ACTIVE_EXCHANGE_STATUSES,
    )
    if exclude_proposal_id:
        query = query.exclude(id=exclude_proposal_id)
    return query.exists()


def lock_book_for_exchange(book):
    if book.status != "reserved":
        book.status = "reserved"
        book.save(update_fields=["status", "updated_at"])


def release_book_from_exchange(book):
    if book and not book_has_active_exchange(book) and book.status == "reserved":
        book.status = "available"
        book.save(update_fields=["status", "updated_at"])


def sync_book_exchange_status(book):
    if not book:
        print("book is none")
        return
    has_active_exchange = book_has_active_exchange(book)
    if has_active_exchange and book.status == "available":
        book.status = "reserved"
        book.save(update_fields=["status", "updated_at"])
        print("book set a reserved")
    elif not has_active_exchange and book.status == "reserved":
        book.status = "available"
        book.save(update_fields=["status", "updated_at"])
        print("book set a available")


def is_book_available_for_exchange(book):
    return (
        book.is_active
        and book.status == "available"
        and not book_has_active_exchange(book)
    )


def apply_book_filters(queryset, filters):
    category = filters.get("category")
    condition = filters.get("condition")
    transfer_type = filters.get("transfer_type")

    if category and str(category).isdigit():
        category_ids = [category]
        category_ids.extend(
            Category.objects.filter(parent_id=category).values_list("id", flat=True)
        )
        queryset = queryset.filter(category_id__in=category_ids)
    if condition and str(condition).isdigit():
        queryset = queryset.filter(condition=condition)
    if transfer_type and transfer_type in dict(Book.TRANSFER_TYPE_CHOICES):
        queryset = queryset.filter(transfer_type=transfer_type)
    return queryset


def apply_book_search(queryset, search_query):
    if not search_query:
        return queryset

    query_filter = Q()
    for term in search_query.split():
        query_filter |= Q(title__icontains=term) | Q(author__icontains=term)
    return queryset.filter(query_filter)


def get_favorite_book_ids(user):
    if not user.is_authenticated:
        return set()
    return set(Favorite.objects.filter(user=user).values_list("book_id", flat=True))


def home_view(request):
    search_query = request.GET.get("q", "").strip()
    active_tab = request.GET.get("tab", "my-book")
    if active_tab not in {"my-book", "recomendation", "recent-added"}:
        active_tab = "my-book"
    selected_filters = {
        "category": request.GET.get("category", "").strip(),
        "condition": request.GET.get("condition", "").strip(),
        "transfer_type": request.GET.get("transfer_type", "").strip(),
    }
    # --- 1. Общий список книг ---
    all_books = apply_book_search(apply_book_filters(
        Book.objects.filter(is_active=True)
        .select_related("owner", "category")
        .prefetch_related("tags"),
        selected_filters,
    ), search_query).order_by("-created_at")
    paginator_all = Paginator(all_books, 12)
    page_all = request.GET.get("page")
    page_obj_all = paginator_all.get_page(page_all)

    # --- 2. Мои книги (с пагинацией) ---
    my_books_page_obj = None
    if request.user.is_authenticated:
        my_books_query = apply_book_search(apply_book_filters(
            Book.objects.filter(owner=request.user, is_active=True)
            .select_related("owner", "category")
            .prefetch_related("tags"),
            selected_filters,
        ), search_query).order_by("-created_at")
        paginator_my = Paginator(my_books_query, 8)  # По 8 книг для компактности
        page_my = request.GET.get("my_page")  # Уникальный ключ для URL
        my_books_page_obj = paginator_my.get_page(page_my)

    # --- 3. Рекомендации ---
    recommended_books = None
    if request.user.is_authenticated:
        # Обычно рекомендации не пагинируют, а просто ограничивают (limit)
        # Но если нужно — логика такая же с ключом ?rec_page=
        recommended_ids = [book.id for book in request.user.get_recommended_books(limit=40)]
        recommended_books = apply_book_search(apply_book_filters(
            Book.objects.filter(id__in=recommended_ids)
            .select_related("owner", "category")
            .prefetch_related("tags"),
            selected_filters,
        ), search_query)
        recommended_books = sorted(
            recommended_books,
            key=lambda book: recommended_ids.index(book.id),
        )[:8]

    # --- 4. Категории ---
    categories = Category.objects.filter(parent__isnull=True)
    context = {
        "page_obj": page_obj_all,  # Основной список
        "my_books": my_books_page_obj,  # Твои книги с пагинацией
        "categories": categories,
        "recommended_books": recommended_books,
        "active_tab": active_tab,
        "search_query": search_query,
        "condition_choices": Book.CONDITION_CHOICES,
        "transfer_type_choices": Book.TRANSFER_TYPE_CHOICES,
        "selected_filters": selected_filters,
        "favorite_book_ids": get_favorite_book_ids(request.user),
    }

    return render(request, "home.html", context)

def signup_view(request):
    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return JsonResponse({"status": "success", "message": "User created"})
        else:
            return JsonResponse({"status": "error", "errors": form.errors}, status=400)

    return render(request, "signup.html")


def signin_view(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        # Проверка на пустые поля
        errors = {}
        if not username:
            errors["username"] = ["Username is required"]
        if not password:
            errors["password"] = ["Password is required"]

        if errors:
            return JsonResponse(
                {
                    "status": "error",
                    "message": "Please fill in all fields",
                    "errors": errors,
                },
                status=400,
            )

        # Аутентификация
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return JsonResponse(
                {
                    "status": "success",
                    "message": "Login successful",
                    "redirect": "/home/",  # или reverse('webapp:home')
                }
            )
        else:
            return JsonResponse(
                {
                    "status": "error",
                    "message": "Invalid username or password",
                    "errors": {"password": ["Invalid username or password"]},
                },
                status=400,
            )

    return render(request, "signin.html")


@login_required
@require_http_methods(["POST"])
def logout_view(request):
    logout(request)
    return redirect("webapp:signin")


def get_tags_api(request):
    """API для получения всех тегов"""
    tags = Tag.objects.all().values("id", "name", "is_adult", "category", "color")
    return JsonResponse(
        {
            "genres": list(tags.filter(category="genre")),
            "themes": list(tags.filter(category="theme")),
            "features": list(tags.filter(category="feature")),
        }
    )


@login_required
def book_create_view(request):
    """Добавление новой книги"""
    if request.method == "POST":
        form = BookForm(request.POST, request.FILES)
        print(request.POST.get("tags"))
        if form.is_valid():
            book = form.save(commit=False)
            book.owner = request.user
            book.status = "available"
            book.save()
            tag_ids = request.POST.getlist("tags")  # или get('tags', '').split(',')
            if tag_ids and tag_ids != ["Enter a list of values."]:
                from .models import Tag

                # Фильтруем только существующие ID
                valid_ids = [int(t) for t in tag_ids if str(t).isdigit()]
                book.tags.set(Tag.objects.filter(id__in=valid_ids))
            else:
                book.tags.clear()

            # Сохраняем дополнительные фото
            photos = request.FILES.getlist("additional_photos")
            for photo in photos:
                BookPhoto.objects.create(
                    book=book, image=photo, is_condition_photo=True
                )

            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return JsonResponse(
                    {
                        "status": "success",
                        "message": "Книга успешно добавлена",
                        "redirect": f"/book/{book.id}/",
                    }
                )

            return redirect("webapp:book_detail", pk=book.id)
        else:
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return JsonResponse(
                    {"status": "error", "errors": form.errors}, status=400
                )
    else:
        form = BookForm()

    # Получаем категории для селекта
    categories = Category.objects.filter(parent__isnull=True)

    return render(
        request,
        "book_form.html",
        {
            "form": form,
            "categories": categories,
            "action": "create",
            "title": "Добавить книгу",
        },
    )


@login_required
def book_edit_view(request, pk):
    """Редактирование книги"""
    book = get_object_or_404(Book, pk=pk, owner=request.user)

    if request.method == "POST":
        form = BookForm(request.POST, request.FILES, instance=book)

        if form.is_valid():
            book = form.save()
            tag_ids = request.POST.getlist("tags")  # или get('tags', '').split(',')
            if tag_ids and tag_ids != ["Enter a list of values."]:
                from .models import Tag

                # Фильтруем только существующие ID
                valid_ids = [int(t) for t in tag_ids if str(t).isdigit()]
                book.tags.set(Tag.objects.filter(id__in=valid_ids))
            else:
                book.tags.clear()
            # Добавляем новые фото
            photos = request.FILES.getlist("additional_photos")
            for photo in photos:
                BookPhoto.objects.create(
                    book=book, image=photo, is_condition_photo=True
                )

            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return JsonResponse(
                    {
                        "status": "success",
                        "message": "Книга успешно обновлена",
                        "redirect": f"/book/{book.id}/",
                    }
                )

            return redirect("webapp:book_detail", pk=book.id)
        else:
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return JsonResponse(
                    {"status": "error", "errors": form.errors}, status=400
                )
    else:
        form = BookForm(instance=book)

    categories = Category.objects.filter(parent__isnull=True)
    existing_photos = book.photos.all()

    return render(
        request,
        "book_form.html",
        {
            "form": form,
            "book": book,
            "categories": categories,
            "existing_photos": existing_photos,
            "action": "edit",
            "title": "Редактировать книгу",
        },
    )


@login_required
@require_http_methods(["POST"])
def book_delete_view(request, pk):
    book = get_object_or_404(Book, pk=pk, owner=request.user, is_active=True)

    if book_has_active_exchange(book):
        message = "Нельзя удалить книгу, пока она участвует в активном обмене"
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"status": "error", "message": message}, status=400)
        messages.error(request, message)
        return redirect("webapp:my_profile")

    book.is_active = False
    book.save(update_fields=["is_active", "updated_at"])
    BookHistory.objects.create(
        book=book,
        action="deleted",
        previous_status=book.status,
        new_status=book.status,
        from_user=request.user,
        notes="Книга удалена владельцем",
    )

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse(
            {
                "status": "success",
                "message": "Книга удалена",
                "book_id": book.id,
            }
        )

    messages.success(request, "Книга удалена")
    return redirect("webapp:my_profile")


def book_detail_view(request, pk):
    book = get_object_or_404(Book, pk=pk, is_active=True)

    context = {
        "book": book,
        "photos": book.photos.all(),
        "history": book.history.all()[:10],
        "is_favorite": (
            request.user.is_authenticated
            and Favorite.objects.filter(user=request.user, book=book).exists()
        ),
    }

    if request.user.is_authenticated and request.user != book.owner:
        book.views_count += 1
        book.save(update_fields=["views_count"])
        context["can_create_exchange"] = is_book_available_for_exchange(book)
        context["user_books"] = (
            Book.objects.filter(
                owner=request.user,
                is_active=True,
                status="available",
            )
            .exclude(id=book.id)
            .exclude(
                models.Q(proposals_for_book__status__in=ACTIVE_EXCHANGE_STATUSES)
                | models.Q(proposals_with_book__status__in=ACTIVE_EXCHANGE_STATUSES)
            )
            .distinct()
        )
    return render(request, "book_detail.html", context)


class BookReadView(DetailView):
    """View для чтения книги с поддержкой txt, html, pdf и epub файлов"""
    DEMO_CHAR_LIMIT = 5000
    FULL_EPUB_CHAR_LIMIT = 250000
    FULL_FB2_CHAR_LIMIT = 250000
    
    model = Book
    template_name = "read_book.html"
    context_object_name = "book"
    slug_url_kwarg = "pk"
    slug_field = "pk"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        book = self.object
        is_owner = self.request.user.is_authenticated and book.owner_id == self.request.user.id
        reader_mode = self._get_reader_mode(book)

        if not is_owner:
            reader_mode = "text"
        
        # Получаем и читаем содержимое файла книги
        book_content = self._read_book_file(book, reader_mode, demo=not is_owner)
        context["book_content"] = book_content
        context["reader_mode"] = reader_mode
        context["book_file_url"] = quote(book.book_file.url, safe="/:%") if book.book_file and is_owner else ""
        context["is_demo"] = not is_owner
        
        return context

    def _get_reader_mode(self, book):
        if not book.book_file:
            return "text"

        _, ext = os.path.splitext(book.book_file.name.lower())
        if ext == ".pdf":
            return "pdf"
        if ext == ".epub":
            return "epub"
        return "text"
    
    def _read_book_file(self, book, reader_mode="text", demo=False):
        """Читает файл книги и возвращает текстовое содержимое"""
        if not book.book_file:
            return "<p>Файл книги не загружен.</p>"

        if reader_mode == "pdf":
            return '<iframe class="reader-pdf-frame" src="{url}" title="PDF reader"></iframe>'.format(
                url=book.book_file.url
            )

        if reader_mode == "epub":
            return '<div class="reader-epub-frame" id="epubReader"></div>'
        
        file_path = book.book_file.path
        
        if not os.path.exists(file_path):
            return "<p>Файл книги не найден на сервере.</p>"
        
        # Определяем расширение файла
        _, ext = os.path.splitext(file_path.lower())

        if ext == ".epub":
            return self._read_epub_html(file_path, demo=demo)

        if ext in [".fb2", ".zip"] or file_path.lower().endswith(".fb2.zip"):
            return self._read_fb2_html(file_path, demo=demo)

        if demo and ext == ".pdf":
            return (
                "<p>Демо PDF пока недоступно для безопасного просмотра.</p>"
                "<p>Полная версия доступна владельцу книги.</p>"
            )
        
        try:
            if ext == ".txt":
                # Читаем txt файл
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                if demo:
                    content = self._strip_gutenberg_header(content)
                # Экранируем HTML и форматируем параграфы
                content = html.escape(content)
                paragraphs = content.split("\n\n")
                formatted = "".join(
                    f"<p>{p.replace(chr(10), '<br>')}</p>" 
                    for p in paragraphs if p.strip()
                )
                if demo:
                    formatted = self._limit_html_demo(formatted)
                return formatted or "<p>Книга пуста.</p>"
            
            elif ext in [".html", ".htm"]:
                # Читаем html файл как есть
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                if demo:
                    content = self._limit_html_demo(content)
                return content
            
            else:
                return f"<p>Неподдерживаемый формат файла: {ext}</p>"
                
        except UnicodeDecodeError:
            # Пробуем другую кодировку
            try:
                with open(file_path, "r", encoding="cp1251") as f:
                    content = f.read()
                if ext == ".txt":
                    content = html.escape(content)
                    paragraphs = content.split("\n\n")
                    return "".join(
                        f"<p>{p.replace(chr(10), '<br>')}</p>" 
                        for p in paragraphs if p.strip()
                    )[: self.DEMO_CHAR_LIMIT]
                return content
            except Exception as e:
                return f"<p>Ошибка чтения файла: {str(e)}</p>"
        
        except Exception as e:
            return f"<p>Ошибка чтения файла: {str(e)}</p>"

    def _limit_html_demo(self, content):
        content = self._strip_gutenberg_header(content)
        if len(content) <= self.DEMO_CHAR_LIMIT:
            return content

        return (
            content[: self.DEMO_CHAR_LIMIT]
            + "<p><strong>Это демо-фрагмент. Полная версия доступна владельцу книги.</strong></p>"
        )

    def _strip_gutenberg_header(self, content):
        marker = re.search(
            r"\*{3}\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK[^*]*\*{3}",
            content,
            flags=re.IGNORECASE,
        )
        if marker:
            return content[marker.end():]
        return content

    def _read_epub_html(self, file_path, demo=False):
        try:
            with zipfile.ZipFile(file_path) as archive:
                names = self._get_epub_spine_files(archive)
                if not names:
                    return "<p>Не удалось найти текстовые главы в EPUB.</p>"

                chunks = []
                max_chars = self.DEMO_CHAR_LIMIT if demo else self.FULL_EPUB_CHAR_LIMIT
                for name in names:
                    content = archive.read(name).decode("utf-8", errors="ignore")
                    body = self._extract_epub_body(content)
                    if not body.strip():
                        continue
                    chunks.append(body)
                    if sum(len(chunk) for chunk in chunks) >= max_chars:
                        break

                content = "\n".join(chunks).strip()
                if not content:
                    return "<p>EPUB не содержит доступного текста.</p>"

                if demo:
                    return self._limit_html_demo(content)

                content = self._strip_gutenberg_header(content)
                if len(content) > self.FULL_EPUB_CHAR_LIMIT:
                    content = content[: self.FULL_EPUB_CHAR_LIMIT]
                return content
        except (zipfile.BadZipFile, KeyError, UnicodeDecodeError, ET.ParseError) as exc:
            return f"<p>Не удалось прочитать EPUB: {str(exc)}</p>"
        except Exception as exc:
            return f"<p>Ошибка чтения EPUB: {str(exc)}</p>"

    def _get_epub_spine_files(self, archive):
        try:
            container = ET.fromstring(archive.read("META-INF/container.xml"))
            rootfile = container.find(".//{*}rootfile")
            if rootfile is None:
                return self._fallback_epub_files(archive)

            opf_path = rootfile.attrib.get("full-path")
            if not opf_path:
                return self._fallback_epub_files(archive)

            opf = ET.fromstring(archive.read(opf_path))
            opf_dir = posixpath.dirname(opf_path)
            manifest = {
                item.attrib.get("id"): item.attrib.get("href")
                for item in opf.findall(".//{*}manifest/{*}item")
                if item.attrib.get("id") and item.attrib.get("href")
            }
            files = []
            for itemref in opf.findall(".//{*}spine/{*}itemref"):
                href = manifest.get(itemref.attrib.get("idref"))
                if not href:
                    continue
                path = posixpath.normpath(posixpath.join(opf_dir, href))
                if path in archive.namelist() and path.lower().endswith((".xhtml", ".html", ".htm")):
                    files.append(path)
            return files or self._fallback_epub_files(archive)
        except Exception:
            return self._fallback_epub_files(archive)

    def _fallback_epub_files(self, archive):
        return [
            name for name in archive.namelist()
            if name.lower().endswith((".xhtml", ".html", ".htm"))
            and "nav" not in name.lower()
            and "toc" not in name.lower()
        ]

    def _extract_epub_body(self, content):
        content = re.sub(r"<\?xml[^>]*>", "", content, flags=re.IGNORECASE)
        content = re.sub(r"<!DOCTYPE[^>]*>", "", content, flags=re.IGNORECASE)
        content = re.sub(r"<script\b[^<]*(?:(?!</script>)<[^<]*)*</script>", "", content, flags=re.IGNORECASE)
        content = re.sub(r"<style\b[^<]*(?:(?!</style>)<[^<]*)*</style>", "", content, flags=re.IGNORECASE)
        match = re.search(r"<body[^>]*>(.*?)</body>", content, flags=re.IGNORECASE | re.DOTALL)
        return match.group(1) if match else content

    def _read_fb2_html(self, file_path, demo=False):
        try:
            xml_content = self._read_fb2_xml(file_path)
            root = ET.fromstring(xml_content)
            bodies = [
                body for body in root.findall(".//{*}body")
                if body.attrib.get("name", "").lower() != "notes"
            ]
            if not bodies:
                return "<p>FB2 не содержит доступного текста.</p>"

            chunks = []
            max_chars = self.DEMO_CHAR_LIMIT if demo else self.FULL_FB2_CHAR_LIMIT
            for body in bodies:
                body_html = self._fb2_children_to_html(body)
                if body_html.strip():
                    chunks.append(body_html)
                if sum(len(chunk) for chunk in chunks) >= max_chars:
                    break

            content = "\n".join(chunks).strip()
            if not content:
                return "<p>FB2 не содержит доступного текста.</p>"

            if demo:
                return self._limit_html_demo(content)

            if len(content) > self.FULL_FB2_CHAR_LIMIT:
                content = content[: self.FULL_FB2_CHAR_LIMIT]
            return content
        except (zipfile.BadZipFile, ET.ParseError, UnicodeDecodeError) as exc:
            return f"<p>Не удалось прочитать FB2: {html.escape(str(exc))}</p>"
        except Exception as exc:
            return f"<p>Ошибка чтения FB2: {html.escape(str(exc))}</p>"

    def _read_fb2_xml(self, file_path):
        if file_path.lower().endswith((".fb2.zip", ".zip")):
            with zipfile.ZipFile(file_path) as archive:
                names = [
                    name for name in archive.namelist()
                    if name.lower().endswith(".fb2")
                ]
                if not names:
                    raise FileNotFoundError("FB2 файл не найден внутри ZIP")
                return archive.read(names[0]).decode("utf-8-sig", errors="ignore")

        with open(file_path, "r", encoding="utf-8-sig") as f:
            return f.read()

    def _fb2_children_to_html(self, node):
        return "".join(self._fb2_node_to_html(child) for child in list(node))

    def _fb2_node_to_html(self, node):
        tag = node.tag.split("}", 1)[-1].lower()

        if tag in {"section", "body"}:
            return self._fb2_children_to_html(node)
        if tag == "title":
            text = self._fb2_text(node)
            return f"<h2>{text}</h2>" if text else ""
        if tag == "subtitle":
            text = self._fb2_text(node)
            return f"<h3>{text}</h3>" if text else ""
        if tag == "p":
            text = self._fb2_text(node)
            return f"<p>{text}</p>" if text else ""
        if tag == "empty-line":
            return "<br>"
        if tag in {"poem", "stanza"}:
            return f'<div class="fb2-{tag}">{self._fb2_children_to_html(node)}</div>'
        if tag == "v":
            text = self._fb2_text(node)
            return f"<p>{text}</p>" if text else ""
        if tag in {"annotation", "epigraph"}:
            content = self._fb2_children_to_html(node)
            return f'<blockquote class="fb2-{tag}">{content}</blockquote>' if content else ""
        if tag in {"binary", "image"}:
            return ""

        text = self._fb2_text(node)
        return f"<p>{text}</p>" if text else self._fb2_children_to_html(node)

    def _fb2_text(self, node):
        return html.escape(" ".join("".join(node.itertext()).split()))


@login_required
def profile_view(request, username=None, user_id=None):
    """Профиль пользователя (по ID или Username)"""

    if user_id:
        user = get_object_or_404(User, id=user_id, is_active=True)
    elif username:
        user = get_object_or_404(User, username=username, is_active=True)
    else:
        user = request.user

    # Определяем режим: свой профиль или чужой
    is_owner = request.user == user
    active_tab = request.GET.get("tab", "books")
    if active_tab not in {"books", "exchanges", "history", "favorites"}:
        active_tab = "books"

    # Книги пользователя
    user_books_qs = Book.objects.filter(owner=user, is_active=True).prefetch_related(
        "tags"
    )
    user_books = Paginator(user_books_qs, 6).get_page(request.GET.get("books_page"))

    # Статистика (используем Q для фильтрации)
    exchanges_count = ExchangeProposal.objects.filter(
        models.Q(sender=user) | models.Q(receiver=user)
    ).count()

    completed_exchanges = ExchangeProposal.objects.filter(
        models.Q(sender=user) | models.Q(receiver=user), status="completed"
    ).count()

    # Предложения обмена
    proposals_qs = ExchangeProposal.objects.filter(
        models.Q(sender=user) | models.Q(receiver=user)
    ).select_related("requested_book", "offered_book", "sender", "receiver").order_by(
        "-updated_at"
    )
    proposals = Paginator(proposals_qs, 5).get_page(request.GET.get("exchanges_page"))

    # История
    history_qs = BookHistory.objects.filter(book__owner=user).select_related("book")
    history = Paginator(history_qs, 8).get_page(request.GET.get("history_page"))

    rating = user.average_rating  # Заглушка
    favorite_books_qs = Book.objects.filter(
        favorited_by__user=user,
        is_active=True,
    ).select_related("owner", "category").prefetch_related("tags").order_by(
        "-favorited_by__created_at"
    )
    favorite_books = Paginator(favorite_books_qs, 6).get_page(
        request.GET.get("favorites_page")
    )

    context = {
        "profile_user": user,  # Лучше назвать profile_user, чтобы не путать с request.user
        "user_books": user_books,
        "user_books_total": user_books_qs.count(),
        "exchanges_count": exchanges_count,
        "completed_exchanges": completed_exchanges,
        "proposals": proposals,
        "history": history,
        "rating": rating,
        "is_owner": is_owner,
        "favorite_books": favorite_books,
        "favorite_book_ids": get_favorite_book_ids(request.user),
        "active_profile_tab": active_tab,
    }

    return render(request, "profile.html", context)


@login_required
def profile_edit(request):
    if request.method == "POST":
        form = ProfileUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            print(form.cleaned_data["about_me"])
            form.save()
            messages.success(request, "Профиль успешно обновлён!")
            return redirect("webapp:my_profile")
    else:
        form = ProfileUpdateForm(instance=request.user)

    return render(request, "profile_edit.html", {"form": form})


@login_required
@require_http_methods(["POST"])
def toggle_favorite(request, book_id):
    book = get_object_or_404(Book, id=book_id, is_active=True)
    favorite, created = Favorite.objects.get_or_create(user=request.user, book=book)
    if not created:
        favorite.delete()

    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"is_favorite": created})
    return redirect(next_url or "webapp:home")


@login_required
@require_http_methods(["POST"])
def accept_exchange_proposal(request, proposal_id):
    """
    Принять предложение обмена.
    Только получатель (receiver) может принять предложение.
    """
    proposal = get_object_or_404(ExchangeProposal, id=proposal_id)

    # Проверка прав
    if proposal.receiver != request.user:
        messages.error(request, "Вы не можете принять это предложение")
        return redirect("webapp:profile")

    # Проверка статуса
    if proposal.status != "pending":
        messages.error(
            request,
            f'Нельзя принять предложение в статусе "{proposal.get_status_display()}"',
        )
        return redirect("webapp:profile")

    # Проверка доступности книги

    with transaction.atomic():
        # Обновляем статус предложения
        proposal.status = "accepted"
        proposal.save()
        # 2. Меняем владельца первой книги
        req_book = proposal.requested_book
        req_book.owner = proposal.sender
        req_book.save()  # <--- КРИТИЧНО: сохраняем саму книгу

        # 3. Меняем владельца второй книги
        if proposal.offered_book is not None:
            off_book = proposal.offered_book

            off_book.owner = proposal.receiver
            off_book.save()  # <--- КРИТИЧНО: сохраняем вторую кни
            # Репутация начисляется автоматически через сигнал

        # Делаем книгу недоступной для других предложений

    notify_exchange_update(proposal=proposal, event_type=EVENT_TYPE["accept_event"])
    messages.success(
        request,
        "Вы приняли предложение обмена! Теперь завершите сделку после получения книги.",
    )
    return redirect("webapp:my_profile")


@login_required
@require_http_methods(["POST"])
def complete_exchange(request, proposal_id):
    """
    Завершить обмен (подтвердить получение книги).
    Начисляется репутация обоим участникам.
    """
    proposal = get_object_or_404(ExchangeProposal, id=proposal_id)

    # Проверка прав - завершить может только получатель
    if proposal.receiver != request.user:
        messages.error(request, "Только получатель может завершить обмен")
        return redirect("webapp:my_profile")

    # Проверка статуса
    if proposal.status != "accepted":
        messages.error(request, "Обмен должен быть сначала принят")
        return redirect("webapp:my_profile")

    with transaction.atomic():
        # 1. Обновляем статус предложения
        proposal.status = "completed"
        proposal.save()
        sync_book_exchange_status(proposal.requested_book)
        sync_book_exchange_status(proposal.offered_book)

    notify_exchange_update(proposal=proposal, event_type=EVENT_TYPE["complete_event"])
    messages.success(request, "Обмен завершен! Теперь вы можете оставить отзыв.")
    return redirect("webapp:leave_review", proposal_id=proposal.id)


@login_required
@require_http_methods(["GET", "POST"])
def leave_review(request, proposal_id):
    """
    Оставить отзыв после завершенного обмена.
    """
    proposal = get_object_or_404(ExchangeProposal, id=proposal_id)

    # Проверка возможности оставить отзыв
    can_review, target = proposal.can_leave_review(request.user)
    if not can_review:
        messages.error(request, target)  # target содержит сообщение об ошибке
        return redirect("webapp:my_profile")

    # Проверка, не оставлен ли уже отзыв
    if Review.objects.filter(exchange=proposal, author=request.user).exists():
        messages.error(request, "Вы уже оставили отзыв по этой сделке")
        return redirect("webapp:my_profile")

    if request.method == "POST":
        score = request.POST.get("score")
        comment = request.POST.get("comment", "")

        try:
            score = int(score)
            if not 1 <= score <= 5:
                raise ValueError
        except (ValueError, TypeError):
            messages.error(request, "Оценка должна быть от 1 до 5")
            return redirect("webapp:leave_review", proposal_id=proposal.id)

        with transaction.atomic():
            Review.objects.create(
                exchange=proposal,
                author=request.user,
                target_user=target,
                score=score,
                comment=comment,
            )
            # Рейтинг пересчитывается автоматически через сигнал

        messages.success(request, "Отзыв успешно оставлен!")
        return redirect("webapp:my_profile")

    return render(
        request,
        "leave_review.html",
        {"proposal": proposal, "target_user": target},
    )


@login_required
@require_http_methods(["POST"])
def reject_exchange_proposal(request, proposal_id):
    """Отклонить предложение обмена."""
    proposal = get_object_or_404(ExchangeProposal, id=proposal_id)

    if request.user not in [proposal.sender, proposal.receiver]:
        messages.error(request, "Вы не можете отклонить это предложение")
        return redirect("webapp:my_profile")

    if proposal.status != "pending":
        messages.error(request, "Нельзя отклонить предложение в текущем статусе")
        return redirect("webapp:my_profile")

    proposal.status = "rejected"
    proposal.save()
    sync_book_exchange_status(proposal.requested_book)
    sync_book_exchange_status(proposal.offered_book)
    notify_exchange_update(proposal=proposal, event_type=EVENT_TYPE["reject_event"])
    messages.info(request, "Предложение отклонено")
    return redirect("webapp:my_profile")


@login_required
@require_http_methods(["POST"])
def create_exchange_proposal(request, book_id):
    """
    Создать предложение обмена на книгу.
    """
    book = get_object_or_404(Book, id=book_id, is_active=True)

    if book.owner == request.user:
        messages.error(request, "Нельзя создать предложение на свою книгу")
        return redirect("webapp:book_detail", pk=book.id)

    proposal_type = request.POST.get("proposal_type", book.transfer_type)
    offered_book_id = request.POST.get("offered_book")
    message = request.POST.get("message", "")

    if proposal_type not in dict(Book.TRANSFER_TYPE_CHOICES):
        return JsonResponse(
            {
                "status": "error",
                "message": "Неверный тип передачи",
            },
            status=400,
        )

    if proposal_type == "exchange" and not offered_book_id:
        return JsonResponse(
            {
                "status": "error",
                "message": "Для обмена нужно выбрать вашу книгу",
            },
            status=400,
        )

    with transaction.atomic():
        book = get_object_or_404(
            Book.objects.select_for_update(), id=book.id, is_active=True
        )
        if book.owner == request.user:
            messages.error(
                request, "Cannot create an exchange proposal for your own book"
            )
            return redirect("webapp:book_detail", pk=book.id)
        if not is_book_available_for_exchange(book):
            return JsonResponse(
                {
                    "status": "error",
                    "message": "This book is already reserved for an active exchange",
                },
                status=400,
            )

        offered_book = None
        if proposal_type == "exchange" and not offered_book_id:
            return JsonResponse(
                {
                    "status": "error",
                    "message": "Для обмена нужно выбрать вашу книгу",
                },
                status=400,
            )

        if offered_book_id:
            offered_book = get_object_or_404(
                Book.objects.select_for_update(),
                id=offered_book_id,
                owner=request.user,
                is_active=True,
            )
            if not is_book_available_for_exchange(offered_book):
                return JsonResponse(
                    {
                        "status": "error",
                        "message": "Your offered book is already reserved for an active exchange",
                    },
                    status=400,
                )

        proposal = ExchangeProposal.objects.create(
            sender=request.user,
            receiver=book.owner,
            requested_book=book,
            offered_book=offered_book,
            message=message,
            status="pending",
        )
        lock_book_for_exchange(book)
        if offered_book:
            lock_book_for_exchange(offered_book)
    notify_exchange_update(proposal=proposal, event_type=EVENT_TYPE["create_event"])
    messages.success(request, "Предложение отправлено!")
    return JsonResponse(
        {
            "status": "success",
            "message": "Предложение отправлено!",
            "proposal_id": proposal.id,
        },
        status=200,
    )


class ChatHistoryView(LoginRequiredMixin, View):
    def get(self, request, proposal_id):
        proposal = get_object_or_404(ExchangeProposal, id=proposal_id)

        if request.user not in [proposal.sender, proposal.receiver]:
            return JsonResponse({"error": "Доступ запрещён"}, status=403)

        messages = ChatMessage.objects.filter(proposal=proposal).select_related(
            "sender"
        )

        return JsonResponse(
            {
                "proposal_id": proposal.id,
                "status": proposal.status,
                "messages": [
                    {
                        "id": msg.id,
                        "sender": {
                            "id": msg.sender.id,
                            "username": msg.sender.username,
                        },
                        "text": msg.text,
                        "timestamp": msg.timestamp.isoformat(),
                        "is_system": msg.is_system,
                    }
                    for msg in messages
                ],
            }
        )


@login_required
def exchange_chat(request, proposal_id):
    proposal = get_object_or_404(ExchangeProposal, id=proposal_id)

    if request.user not in [proposal.sender, proposal.receiver]:
        return HttpResponseForbidden("Вы не участвуете в этом обмене")

    messages = proposal.chat_messages.select_related("sender").all()

    return render(
        request,
        "exchange_chat.html",
        {
            "proposal": proposal,
            "messages": messages,
        },
    )


@login_required
@require_http_methods(["POST"])
def update_avatar(request):
    if "avatar" in request.FILES:
        user = request.user
        user.avatar = request.FILES["avatar"]
        print(user.avatar)
        user.save()

        return JsonResponse({"success": True, "url": user.avatar.url})
    return JsonResponse({"success": False}, status=400)


def notify_exchange_update(proposal, event_type):
    channel_layer = get_channel_layer()

    import logging

    logger = logging.getLogger(__name__)

    logger.info(
        f"[WS] notify_exchange_update called: proposal={proposal.id}, event_type={event_type}"
    )
    logger.info(
        f"[WS] sender_id={proposal.sender_id}, receiver_id={proposal.receiver_id}"
    )

    def avatar_url(user):
        return user.avatar.url if user.avatar else None

    base_data = {
        "proposal_id": proposal.id,
        "sender_id": proposal.sender_id,  # ← добавить
        "receiver_id": proposal.receiver_id,  # ← добавить
        "status": proposal.status,
        "status_display": proposal.get_status_display(),
        "updated_at": proposal.updated_at.isoformat(),
        "created_at": proposal.created_at.isoformat(),
        "requested_book_title": proposal.requested_book.title
        if proposal.requested_book
        else None,
        "offered_book_title": proposal.offered_book.title
        if proposal.offered_book
        else None,
        "unread_count": 1,
    }

    # Отправителю: партнёр = receiver
    sender_payload = {
        "type": "exchange_update",
        "event_type": event_type,
        "data": {
            **base_data,
            "sender_name": proposal.sender.username,
            "sender_avatar_url": avatar_url(proposal.sender),
            "receiver_name": proposal.receiver.username,  # ← для fallback
            "receiver_avatar_url": avatar_url(proposal.receiver),
        },
    }

    # Получателю: партнёр = sender
    receiver_payload = {
        "type": "exchange_update",
        "event_type": event_type,
        "data": {
            **base_data,
            "sender_name": proposal.sender.username,
            "sender_avatar_url": avatar_url(proposal.sender),
            "receiver_name": proposal.receiver.username,  # ← для полноты
            "receiver_avatar_url": avatar_url(proposal.receiver),
        },
    }

    async_to_sync(channel_layer.group_send)(
        f"user_{proposal.sender_id}", sender_payload
    )
    async_to_sync(channel_layer.group_send)(
        f"user_{proposal.receiver_id}", receiver_payload
    )


REVIEW_SCORE_LABELS = {
    1: "Ужасно",
    2: "Плохо",
    3: "Нормально",
    4: "Хорошо",
    5: "Отлично",
}


def user_reviews(request, user_id):
    """
    Страница отзывов о пользователе с пагинацией.

    Args:
        request: HTTP запрос
        user_id: ID пользователя, о котором показываются отзывы

    Returns:
        HttpResponse с отрендеренным шаблоном
    """
    target_user = get_object_or_404(User, id=user_id)

    # Все отзывы о пользователе, отсортированные по дате (новые сверху)
    reviews_qs = (
        Review.objects.filter(target_user=target_user)
        .select_related(
            "author", "exchange", "exchange__offered_book", "exchange__requested_book"
        )
        .order_by("-created_at")
    )

    # --- Пагинация ---
    paginator = Paginator(reviews_qs, per_page=10)
    page_number = request.GET.get("page", 1)
    page_obj = paginator.get_page(page_number)

    # --- Статистика рейтинга ---
    # Средняя оценка
    avg_score = reviews_qs.aggregate(avg=Avg("score"))["avg"]
    avg_score = round(avg_score, 1) if avg_score else None

    # Общее количество отзывов
    total_reviews = reviews_qs.count()

    # Распределение по звёздам (5, 4, 3, 2, 1)
    score_counts = dict(
        reviews_qs.values("score")
        .annotate(count=Count("id"))
        .values_list("score", "count")
    )

    rating_distribution = []
    for star in range(5, 0, -1):
        count = score_counts.get(star, 0)
        percent = round((count / total_reviews) * 100) if total_reviews > 0 else 0
        rating_distribution.append((star, count, percent))

    # --- Проверка возможности оставить отзыв ---
    can_review = False
    exchange_id = None

    if request.user.is_authenticated and request.user != target_user:
        # Ищем завершённый обмен, по которому ещё нет отзыва
        completed_exchange = (
            ExchangeProposal.objects.filter(
                Q(sender=request.user, receiver=target_user)
                | Q(receiver=request.user, sender=target_user),
                status="completed",
            )
            .exclude(reviews__author=request.user)
            .first()
        )

        if completed_exchange:
            can_review = True
            exchange_id = completed_exchange.id

    # --- Контекст для шаблона ---
    context = {
        "target_user": target_user,
        "reviews": page_obj,
        "page_obj": page_obj,
        "paginator": paginator,
        "is_paginated": page_obj.has_other_pages(),
        "page_range": get_page_range(page_obj),
        "total_reviews": total_reviews,
        "avg_score": avg_score,
        "rating_distribution": rating_distribution,
        "can_review": can_review,
        "exchange_id": exchange_id,
    }

    return render(request, "user_reviews.html", context)


def get_page_range(page_obj, window=2):
    """
    Формирует диапазон номеров страниц для пагинации.
    Показывает окно вокруг текущей страницы + первую и последнюю.

    Args:
        page_obj: объект страницы от Paginator
        window: количество страниц с каждой стороны от текущей

    Returns:
        list[int]: список номеров страниц для отображения
    """
    current = page_obj.number
    total = page_obj.paginator.num_pages

    start = max(1, current - window)
    end = min(total, current + window)

    return list(range(start, end + 1))


@login_required
def add_review(request, user_id):
    """
    Обработка POST-запроса на создание отзыва.

    Args:
        request: HTTP POST запрос
        user_id: ID пользователя, которому оставляют отзыв

    Returns:
        Redirect на страницу отзывов
    """
    if request.method != "POST":
        return redirect("webapp:user_reviews", user_id=user_id)

    target_user = get_object_or_404(User, id=user_id)

    # Нельзя оставить отзыв самому себе
    if request.user == target_user:
        messages.error(request, "Нельзя оставить отзыв самому себе")
        return redirect("webapp:user_reviews", user_id=user_id)

    # Получаем данные из формы
    try:
        score = int(request.POST.get("score", 0))
        comment = request.POST.get("comment", "").strip()
        exchange_id = request.POST.get("exchange_id")
    except (ValueError, TypeError):
        messages.error(request, "Некорректные данные формы")
        return redirect("webapp:user_reviews", user_id=user_id)

    # Валидация оценки
    if not (1 <= score <= 5):
        messages.error(request, "Оценка должна быть от 1 до 5")
        return redirect("webapp:user_reviews", user_id=user_id)

    # Проверяем обмен
    if not exchange_id:
        messages.error(request, "Не указан обмен")
        return redirect("webapp:user_reviews", user_id=user_id)

    exchange = get_object_or_404(ExchangeProposal, id=exchange_id, status="completed")

    # Проверяем, что текущий пользователь участвовал в обмене
    if request.user not in [exchange.sender, exchange.receiver]:
        messages.error(request, "Вы не участвовали в этом обмене")
        return redirect("webapp:user_reviews", user_id=user_id)

    # Проверяем, что отзыв ещё не оставлен
    if Review.objects.filter(exchange=exchange, author=request.user).exists():
        messages.error(request, "Вы уже оставили отзыв по этому обмену")
        return redirect("webapp:user_reviews", user_id=user_id)

    # Создаём отзыв
    try:
        review = Review.objects.create(
            exchange=exchange,
            author=request.user,
            target_user=target_user,
            score=score,
            comment=comment,
        )
        messages.success(request, "Отзыв успешно добавлен!")
    except Exception as e:
        messages.error(request, f"Ошибка при сохранении отзыва: {str(e)}")

    return redirect("webapp:user_reviews", user_id=user_id)
