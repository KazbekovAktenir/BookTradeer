from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator, MaxValueValidator
from phonenumber_field.modelfields import PhoneNumberField
import os
import uuid

# Create your models here.
class User(AbstractUser):
    # Set email to unique so it can be used for logins later if desired
    email = models.EmailField(unique=True)
    
    fullname = models.CharField(max_length=255, blank=True,verbose_name='ФИО')
    age = models.PositiveIntegerField(null=True, blank=True,verbose_name='Возраст')
    country = models.CharField(max_length=100, blank=True,verbose_name='Страна')
    city = models.CharField(max_length=100, blank=True,verbose_name='Город')
    phone_number = PhoneNumberField(
        region="KG",  # Автоматическая проверка для Кыргызстана
        verbose_name="Номер телефона",
        help_text="Формат: +996 XXX XX XX XX или 0XXX XX XX XX",blank=True,null=True
    )
    
    about_me = models.TextField(
        max_length=500,
        blank=True,
        verbose_name='О себе',
        help_text='Расскажите немного о себе (макс. 500 символов)'
    )
    
    # Новые поля для рейтинга и репутации
    reputation = models.IntegerField(default=0, verbose_name='Репутация')
    average_rating = models.FloatField(default=0.0, verbose_name='Средний рейтинг')
    review_count = models.PositiveIntegerField(default=0, verbose_name='Количество отзывов')
    
    # Флаги для одноразовых бонусов
    _phone_bonus_applied = models.BooleanField(default=False, editable=False)
    _fullname_bonus_applied = models.BooleanField(default=False, editable=False)

    avatar = models.ImageField(upload_to="users-avatar/", blank=True, null=True)
    latitude = models.FloatField(null=True, blank=True, verbose_name="Широта")
    longitude = models.FloatField(null=True, blank=True, verbose_name="Долгота")

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'

    def __str__(self):
        return self.username
    
    def recalculate_rating(self):
        """Пересчитать средний рейтинг на основе отзывов"""
        reviews = Review.objects.filter(target_user=self)
        self.review_count = reviews.count()
        if self.review_count > 0:
            self.average_rating = round(reviews.aggregate(
                avg=models.Avg('score')
            )['avg'] or 0.0, 2)
        else:
            self.average_rating = 0.0
        self.save(update_fields=['average_rating', 'review_count'])

    def get_recommended_books(self, limit=8):
        """
        Упрощённая рекомендация книг на основе:
        1. Тегов книг пользователя
        2. Категорий книг пользователя
        3. Исключаем свои книги и уже обменянные/подаренные
        """
        from django.db.models import Count, Q

        def unique_by_id(books):
            seen_ids = set()
            unique_books = []
            for book in books:
                if book.id in seen_ids:
                    continue
                seen_ids.add(book.id)
                unique_books.append(book)
            return unique_books

        # Собираем теги и категории из книг пользователя
        user_books = self.books.filter(is_active=True)

        if not user_books.exists():
            # У пользователя нет книг — возвращаем популярные новинки
            return list(
                Book.objects.filter(is_active=True, status="available")
                .exclude(owner=self)
                .order_by("-views_count")[:limit]
            )

        # Извлекаем ID тегов и категорий
        user_tags = set()
        user_categories = set()

        for book in user_books.prefetch_related("tags"):
            user_tags.update(book.tags.values_list("id", flat=True))
            if book.category_id:
                user_categories.add(book.category_id)

        # Считаем "очки совпадения" для каждой книги
        # Чем больше общих тегов/категорий — тем выше в списке
        recommendations_qs = (
            Book.objects.filter(is_active=True, status="available")
            .exclude(owner=self)
            .exclude(status__in=["exchanged", "gifted", "unavailable"])
            .annotate(
                tag_matches=Count(
                    "tags", filter=Q(tags__id__in=user_tags), distinct=True
                ),
                category_matches=Count(
                    "category",
                    filter=Q(category__id__in=user_categories),
                    distinct=True,
                ),
            )
            .filter(Q(tag_matches__gt=0) | Q(category_matches__gt=0))
            .distinct()
            .order_by(
                "-tag_matches",  # Сначала по совпадению тегов
                "-category_matches",  # Потом по категории
                "-created_at",  # Новые выше при равных очках
            )
        )
        recommendations = unique_by_id(recommendations_qs[:limit])

        # Если совпадений мало — добиваем популярными
        if len(recommendations) < limit:
            existing_ids = [book.id for book in recommendations]
            extra = (
                Book.objects.filter(is_active=True, status="available")
                .exclude(owner=self)
                .exclude(id__in=existing_ids)
                .exclude(status__in=["exchanged", "gifted", "unavailable"])
                .distinct()
                .order_by("-views_count")[: limit - len(recommendations)]
            )

            # Django QuerySet нельзя просто склеить, поэтому возвращаем список
            return unique_by_id(recommendations + list(extra))[:limit]

        return recommendations


class Tag(models.Model):
    """Теги/жанры книг"""

    name = models.CharField(max_length=50, unique=True, verbose_name="Название")
    slug = models.SlugField(unique=True)
    is_adult = models.BooleanField(default=False, verbose_name="18+")
    category = models.CharField(
        max_length=20,
        choices=[
            ("genre", "Жанр"),
            ("theme", "Тема"),
            ("feature", "Особенность"),
        ],
        default="genre",
        verbose_name="Категория тега",
    )
    color = models.CharField(
        max_length=20,
        default="default",
        choices=[
            ("default", "Серый"),
            ("red", "Красный (18+)"),
            ("blue", "Синий"),
            ("green", "Зелёный"),
        ],
        verbose_name="Цвет",
    )

    class Meta:
        verbose_name = "Тег"
        verbose_name_plural = "Теги"
        ordering = ["category", "name"]

    def __str__(self):
        return self.name


def book_cover_path(instance, filename):
    """Генерация пути для обложки книги"""
    ext = filename.split(".")[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    return os.path.join("books/covers/", filename)


def book_photo_path(instance, filename):
    """Генерация пути для дополнительных фото состояния"""
    ext = filename.split(".")[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    return os.path.join("books/photos/", filename)


def book_file_path(instance, filename):
    """Генерация пути для файла книги"""
    ext = filename.split(".")[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    return os.path.join("books/files/", filename)


class Category(models.Model):
    """Категории книг"""

    name = models.CharField(max_length=100, verbose_name="Название")
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True, verbose_name="Описание")
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
        verbose_name="Родительская категория",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Book(models.Model):
    """Статусы книги"""

    STATUS_CHOICES = [
        ("available", "Доступна"),
        ("reserved", "Зарезервирована"),
        ("exchanged", "Обменяна"),
        ("gifted", "Подарена"),
        ("borrowed", "Временно передана"),
        ("unavailable", "Недоступна"),
    ]

    """Типы передачи"""
    TRANSFER_TYPE_CHOICES = [
        ("exchange", "Обмен"),
        ("gift", "Подарок"),
        ("sale", "Продажа"),
    ]

    """Состояния книги"""
    CONDITION_CHOICES = [
        (5, "Новая"),
        (4, "Отличное"),
        (3, "Хорошее"),
        (2, "Удовлетворительное"),
        (1, "Плохое"),
    ]

    # Основная информация
    title = models.CharField(max_length=255, verbose_name="Название")
    author = models.CharField(max_length=255, verbose_name="Автор")
    description = models.TextField(blank=True, verbose_name="Описание")
    isbn = models.CharField(max_length=13, blank=True, verbose_name="ISBN")
    year_published = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1000), MaxValueValidator(2100)],
        verbose_name="Год издания",
    )
    publisher = models.CharField(
        max_length=255, blank=True, verbose_name="Издательство"
    )
    pages = models.PositiveIntegerField(
        null=True, blank=True, verbose_name="Количество страниц"
    )

    # Классификация
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        related_name="books",
        verbose_name="Категория",
    )
    tags = models.ManyToManyField(
        Tag, blank=True, related_name="books", verbose_name="Теги"
    )

    # Изображения
    cover_image = models.ImageField(
        upload_to=book_cover_path, blank=True, null=True, verbose_name="Обложка"
    )
    book_file = models.FileField(
        upload_to=book_file_path,
        blank=True,
        null=True,
        verbose_name="Файл книги",
    )

    # Состояние и статус
    condition = models.IntegerField(
        choices=CONDITION_CHOICES, default=3, verbose_name="Состояние книги"
    )
    condition_description = models.TextField(
        blank=True, verbose_name="Описание состояния"
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="available",
        verbose_name="Статус",
    )

    # Тип передачи
    transfer_type = models.CharField(
        max_length=20,
        choices=TRANSFER_TYPE_CHOICES,
        default="exchange",
        verbose_name="Тип передачи",
    )
    transfer_terms = models.TextField(blank=True, verbose_name="Условия передачи")

    # Цена (для продажи или обмена)
    price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Цена"
    )

    # Владелец и даты
    owner = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="books", verbose_name="Владелец"
    )
    latitude = models.FloatField(null=True, blank=True, verbose_name="Широта")
    longitude = models.FloatField(null=True, blank=True, verbose_name="Долгота")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Добавлена")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлена")

    # Метаданные
    views_count = models.PositiveIntegerField(default=0, verbose_name="Просмотры")
    is_active = models.BooleanField(default=True, verbose_name="Активна")

    class Meta:
        verbose_name = "Книга"
        verbose_name_plural = "Книги"
        ordering = ["-created_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Сохраняем статус, который был в базе до изменений
        self._previous_status = self.status

    def __str__(self):
        return f"{self.title} — {self.author}"

    def get_condition_display_class(self):
        """CSS класс для отображения состояния"""
        classes = {
            5: "condition-excellent",
            4: "condition-good",
            3: "condition-normal",
            2: "condition-worn",
            1: "condition-bad",
        }
        return classes.get(self.condition, "condition-normal")

    def can_be_transferred(self):
        """Проверка, можно ли передать книгу"""
        return self.status == "available"

    def get_tags_list(self):
        """Получить список тегов"""
        return [tag.strip() for tag in self.tags.split(",") if tag.strip()]


class BookPhoto(models.Model):
    """Дополнительные фото книги (состояние, детали)"""

    book = models.ForeignKey(
        Book, on_delete=models.CASCADE, related_name="photos", verbose_name="Книга"
    )
    image = models.ImageField(upload_to=book_photo_path, verbose_name="Фото")
    caption = models.CharField(max_length=255, blank=True, verbose_name="Подпись")
    is_condition_photo = models.BooleanField(
        default=True, verbose_name="Фото состояния"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Фото книги"
        verbose_name_plural = "Фото книги"
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"Фото {self.book.title}"


class Favorite(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="favorites",
        verbose_name="Пользователь",
    )
    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name="favorited_by",
        verbose_name="Книга",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Добавлено")

    class Meta:
        verbose_name = "Избранная книга"
        verbose_name_plural = "Избранные книги"
        unique_together = ("user", "book")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} -> {self.book}"


class BookHistory(models.Model):
    """История книги (владельцы, статусы, операции)"""

    ACTION_CHOICES = [
        ("created", "Создана"),
        ("updated", "Обновлена"),
        ("status_changed", "Изменён статус"),
        ("transferred", "Передана"),
        ("reserved", "Зарезервирована"),
        ("returned", "Возвращена"),
        ("deleted", "Удалена"),
    ]

    book = models.ForeignKey(
        Book, on_delete=models.CASCADE, related_name="history", verbose_name="Книга"
    )
    action = models.CharField(
        max_length=20, choices=ACTION_CHOICES, verbose_name="Действие"
    )
    previous_status = models.CharField(
        max_length=20, blank=True, verbose_name="Предыдущий статус"
    )
    new_status = models.CharField(
        max_length=20, blank=True, verbose_name="Новый статус"
    )
    from_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transfers_out",
        verbose_name="От кого",
    )
    to_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transfers_in",
        verbose_name="Кому",
    )
    notes = models.TextField(blank=True, verbose_name="Примечания")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата")

    class Meta:
        verbose_name = "Запись истории"
        verbose_name_plural = "История книги"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.book.title}: {self.get_action_display()}"


class ExchangeProposal(models.Model):
    """Предложение обмена/передачи книги"""

    STATUS_CHOICES = [
        ("pending", "На рассмотрении"),
        ("accepted", "Принято"),
        ("rejected", "Отклонено"),
        ("completed", "Завершено"),
        ("cancelled", "Отменено"),
    ]

    sender = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="proposals_sent",
        verbose_name="Отправитель",
    )
    receiver = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="proposals_received",
        verbose_name="Получатель",
    )
    requested_book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name="proposals_for_book",
        verbose_name="Запрашиваемая книга",
        blank=True,
        null=True,
    )
    offered_book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name="proposals_with_book",
        verbose_name="Предлагаемая книга",
        null=True,
        blank=True,
        help_text="Книга, которую предлагают в обмен (может быть пустым для подарка)",
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="pending", verbose_name="Статус"
    )
    message = models.TextField(blank=True, verbose_name="Сообщение")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = 'Предложение обмена'
        verbose_name_plural = 'Предложения обмена'

    def __str__(self):
        return f'{self.sender} → {self.receiver}: {self.requested_book.title}'

    @property
    def has_review_from(self):
        """Проверяет, оставил ли пользователь отзыв"""
        return self.reviews.values_list("author_id", flat=True)

    def can_leave_review(self, user):
        """Проверяет, может ли конкретный пользователь оставить отзыв"""
        # 1. Проверка статуса
        if self.status != 'completed':
            return False, "Обмен не завершён"

        # 2. Проверка участия
        if user not in [self.sender, self.receiver]:
            return False, "Вы не участвуете в обмене"

        # 3. Проверка: оставлял ли ЭТОТ пользователь отзыв для ЭТОГО обмена
        # Обращаемся к связанному менеджеру отзывов (related_name в модели Review должен быть 'reviews')
        if self.reviews.filter(author=user).exists():
            return False, "Вы уже оставили отзыв об этом обмене"

        # Определяем, на кого будет отзыв (цель отзыва)
        target = self.receiver if user == self.sender else self.sender

        return True, target

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.sender == self.receiver:
            raise ValidationError('Нельзя создать предложение самому себе')



class Review(models.Model):
    """Отзыв о пользователе после завершенного обмена"""

    exchange = models.ForeignKey(
        ExchangeProposal,
        on_delete=models.CASCADE,
        related_name="reviews",
        verbose_name="Сделка обмена",
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='reviews_given',
        verbose_name='Автор отзыва'
    )
    target_user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='reviews_received',
        verbose_name='Получатель отзыва'
    )
    score = models.IntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        verbose_name='Оценка',
        help_text='Оценка от 1 до 5'
    )
    comment = models.TextField(blank=True, verbose_name='Комментарий')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')

    class Meta:
        verbose_name = 'Отзыв'
        verbose_name_plural = 'Отзывы'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.author} → {self.target_user}: {self.score}★'

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.author == self.target_user:
            raise ValidationError('Нельзя оставить отзыв самому себе')
        if self.exchange.status != 'completed':
            raise ValidationError('Отзыв можно оставить только после завершения обмена')


class ChatMessage(models.Model):
    """Сообщение в чате предложения обмена"""

    proposal = models.ForeignKey(
        "ExchangeProposal",
        on_delete=models.CASCADE,
        related_name="chat_messages",
        verbose_name="Предложение обмена",
    )
    sender = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="chat_messages_sent",
        verbose_name="Отправитель",
    )
    text = models.TextField(verbose_name="Текст сообщения")
    timestamp = models.DateTimeField(auto_now_add=True, verbose_name="Время отправки")
    is_system = models.BooleanField(default=False, verbose_name="Системное сообщение")

    class Meta:
        verbose_name = "Сообщение чата"
        verbose_name_plural = "Сообщения чата"
        ordering = ["timestamp"]

    def __str__(self):
        return f"{self.sender}: {self.text[:50]}..."
