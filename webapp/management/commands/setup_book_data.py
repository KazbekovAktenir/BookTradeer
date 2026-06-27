from django.core.management.base import BaseCommand
from pytils.translit import slugify
from webapp.models import Category, Tag  # Замените your_app на ваше приложение

class Command(BaseCommand):
    help = 'Заполняет категории и автоматически дублирует подкатегории в теги'

    def handle(self, *args, **options):
        # Структура: Родитель -> Список подкатегорий (жанров)
        Category.objects.all().delete()
        Tag.objects.all().delete()
        data = {
            'Художественная литература': {
                'slug': 'fiction',
                'children': ['Научная фантастика', 'Ужасы', 'Романтика', 'Детективы', 'Фэнтези']
            },
            'Прикладная литература': {
                'slug': 'non-fiction',
                'children': ['Психология', 'Бизнес и финансы', 'Кулинария', 'Искусство и дизайн', 'Здоровье']
            },
            'Для учебы': {
                'slug': 'study',
                'children': ['Программирование', 'История', 'Математика', 'Иностранные языки']
            },
            'Детские книги': {
                'slug': 'kids',
                'children': ['Сказки', 'Развивающие игры']
            }
        }
        self.stdout.write(self.style.SUCCESS('Синхронизация категорий и тегов...'))
        for parent_name, info in data.items():
            parent_cat, _ = Category.objects.get_or_create(
                name=parent_name,
                defaults={'slug': info['slug']}
            )

            for child_name in info['children']:
                # Используем транслитерацию или простой slugify
                child_slug = slugify(child_name) 
                # Создаем подкатегорию
                # Category.objects.get_or_create(
                #     name=child_name,
                #     parent=parent_cat,
                #     defaults={'slug': child_slug}
                # )

                # 2. АВТОМАТИКА: Настройка цвета тегов в зависимости от раздела
                if parent_name == 'Художественная литература':
                    tag_color = 'blue'
                elif parent_name == 'Прикладная литература':
                    tag_color = 'green'  # Зеленый для прикладной (ассоциация с ростом/пользой)
                elif parent_name == 'Для учебы':
                    tag_color = 'default' # Серый для строгой учебы
                else:
                    tag_color = 'default'
                print(child_slug)
                Tag.objects.get_or_create(
                    slug=child_slug,
                    defaults={
                        'name': child_name,
                        'category': 'genre',
                        'color': tag_color
                    }
                )

        # 3. Дополнительные тематические теги для Прикладной литературы
        # (теги, которые не являются категориями, но важны для Non-fiction)
        extra_tags = [
            ('Личный опыт', 'personal-experience', 'theme', 'default'),
            ('Интервью', 'interview', 'theme', 'default'),
            ('Пошаговое руководство', 'tutorial', 'feature', 'green'),
            ('Иллюстрированное издание', 'illustrated', 'feature', 'blue'),
        ]

        for name, slug, cat_type, color in extra_tags:
            Tag.objects.get_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'category': cat_type,
                    'color': color
                }
            )
        self.stdout.write(self.style.SUCCESS('Готово! Категории и теги синхронизированы.'))