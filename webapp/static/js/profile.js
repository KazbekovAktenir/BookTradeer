
document.addEventListener('DOMContentLoaded', function () {

    // Табы
    const tabs = document.querySelectorAll('.bt-tab');
    const contents = document.querySelectorAll('.bt-tab-content');

    tabs.forEach(tab => {
        tab.addEventListener('click', function () {
            const targetId = 'tab-' + this.dataset.tab;

            tabs.forEach(t => t.classList.remove('active'));
            this.classList.add('active');

            contents.forEach(c => c.classList.add('bt-hidden'));
            document.getElementById(targetId).classList.remove('bt-hidden');

            const url = new URL(window.location.href);
            url.searchParams.set('tab', this.dataset.tab);
            url.searchParams.delete('books_page');
            url.searchParams.delete('exchanges_page');
            url.searchParams.delete('history_page');
            url.searchParams.delete('favorites_page');
            window.history.replaceState({}, '', `${url.pathname}?${url.searchParams.toString()}`);
        });
    });

    // Клик по карточке книги
    document.querySelectorAll('.bt-book-card').forEach(card => {
        card.addEventListener('click', function (e) {
            if (e.target.closest('.bt-book-actions')) return;
            window.location.href = `/book/${this.dataset.book}/`;
        });
    });


    //Загрузка аватара
    const avatarInput = document.getElementById('avatar-input');
    if (!avatarInput) return;

    avatarInput.addEventListener('change', function() {
        const file = this.files[0];
        if (file) {
            const formData = new FormData();
            formData.append('avatar', file);

            // Получаем актуальный CSRF-токен
            const csrftoken = getCookie('csrftoken');

            fetch('upload-avatar/', {
                method: 'POST',
                body: formData,
                headers: {
                    'X-CSRFToken': csrftoken // Используем полученный токен
                }
            })
            .then(response => {
                if (!response.ok) throw new Error('Network response was not ok');
                return response.json();
            })
            .then(data => {
                if (data.success) {
                    // Находим контейнер аватара
                    const preview = document.getElementById('avatar-preview');
                    
                    // Плавно заменяем содержимое на новое изображение
                    preview.innerHTML = `<img src="${data.url}" alt="Avatar" class="avatar-img">`;
                    
                    console.log('Аватар успешно обновлен:', data.url);
                } else {
                    alert('Ошибка: ' + (data.error || 'Не удалось загрузить файл'));
                }
            })
            .catch(error => {
                console.error('Ошибка при отправке:', error);
                alert('Произошла ошибка при соединении с сервером');
            });
        }
    });


});

function editProfile() {
    showToast('Редактирование профиля', 'info');
    window.location.href = 'profile/edit';
}

function editAvatar() {
    showToast('Изменение аватара', 'info');
}

document.addEventListener('DOMContentLoaded', () => {
    const deleteButtons = document.querySelectorAll('.js-delete-book');

    deleteButtons.forEach(button => {
        button.addEventListener('click', function (event) {
            event.preventDefault();
            event.stopPropagation();
            deleteBook(this);
        });
    });
});

async function deleteBook(button) {
    const url = button.dataset.deleteUrl;
    const card = button.closest('.bt-book-card');

    if (!url || !confirm('Удалить книгу?')) {
        return;
    }

    button.disabled = true;

    try {
        const response = await fetch(url, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCookie('csrftoken'),
                'X-Requested-With': 'XMLHttpRequest'
            }
        });
        const data = await response.json();

        if (!response.ok || data.status !== 'success') {
            throw new Error(data.message || 'Не удалось удалить книгу');
        }

        if (card) {
            card.remove();
        }
        showToast(data.message || 'Книга удалена', 'success');
    } catch (error) {
        showToast(error.message || 'Ошибка удаления книги', 'error');
        button.disabled = false;
    }
}
