import os
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

User = get_user_model()

class Command(BaseCommand):
    help = 'Автоматическое создание суперпользователя'

    def handle(self, *args, **options):
        # Данные можно прописать здесь или брать из переменных окружения (ENV)
        username = 'admin'
        email = 'admin@lancelot.kg'
        password = 'superpassword123'

        if not User.objects.filter(username=username).exists():
            self.stdout.write(f'Создаю суперпользователя {username}...')
            
            # create_superuser сам хеширует пароль и ставит нужные флаги
            User.objects.create_superuser(
                username=username,
                email=email,
                password=password
            )
            
            self.stdout.write(self.style.SUCCESS(f'Админ {username} успешно создан!'))
        else:
            self.stdout.write(self.style.WARNING(f'Пользователь {username} уже существует.'))