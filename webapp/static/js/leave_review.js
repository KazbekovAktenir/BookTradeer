
document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('reviewForm');
    const starRating = document.getElementById('starRating');
    const ratingText = document.getElementById('ratingText');
    const ratingHint = document.getElementById('ratingHint');
    const comment = document.getElementById('comment');
    const charCount = document.getElementById('charCount');
    const commentHint = document.getElementById('commentHint');
    const submitBtn = document.getElementById('submitBtn');
    const stars = starRating.querySelectorAll('input[type="radio"]');

    // Тексты для оценок
    const ratingLabels = {
        1: 'Ужасно 😠',
        2: 'Плохо 😞',
        3: 'Нормально 😐',
        4: 'Хорошо 🙂',
        5: 'Отлично! 😍'
    };

    // Цвета для оценок (CSS переменные)
    const ratingColors = {
        1: '#ef4444', // danger
        2: '#f97316', // orange
        3: '#f59e0b', // warning
        4: '#84cc16', // lime
        5: '#10b981'  // success
    };

    let currentRating = 0;

    // Обработка выбора рейтинга
    stars.forEach(star => {
        star.addEventListener('change', function() {
            currentRating = parseInt(this.value);
            updateRatingDisplay(currentRating);
            validateForm();
        });
    });

    // Hover эффекты для предпросмотра
    const labels = starRating.querySelectorAll('label');
    labels.forEach((label, index) => {
        label.addEventListener('mouseenter', function() {
            const value = 5 - index; // индексы в обратном порядке из-за CSS
            previewRating(value);
        });
    });

    starRating.addEventListener('mouseleave', function() {
        updateRatingDisplay(currentRating);
    });

    function previewRating(value) {
        ratingText.textContent = ratingLabels[value];
        ratingText.style.color = ratingColors[value];
    }

    function updateRatingDisplay(value) {
        if (value === 0) {
            ratingText.textContent = 'Выберите оценку';
            ratingText.style.color = 'var(--text-secondary)';
            ratingHint.innerHTML = '<i class="bi bi-info-circle me-1"></i>Нажмите на звезду для оценки';
            ratingHint.className = 'validation-hint text-center';
        } else {
            ratingText.textContent = ratingLabels[value];
            ratingText.style.color = ratingColors[value];
            ratingHint.innerHTML = `<i class="bi bi-check-circle-fill me-1"></i>Вы выбрали ${value} ${declOfNum(value, ['звезду', 'звезды', 'звезд'])}`;
            ratingHint.className = 'validation-hint text-center valid';
        }
    }

    // Счетчик символов
    comment.addEventListener('input', function() {
        const length = this.value.length;
        charCount.textContent = length;
        
        if (length > 0) {
            commentHint.innerHTML = '<i class="bi bi-check-circle-fill me-1"></i>Комментарий добавлен';
            commentHint.className = 'validation-hint valid';
        } else {
            commentHint.innerHTML = '<i class="bi bi-check-circle me-1"></i>Необязательно, но поможет другим пользователям';
            commentHint.className = 'validation-hint';
        }

        // Валидация длины
        if (length > 1000) {
            charCount.style.color = 'var(--danger-color)';
            this.classList.add('is-invalid');
        } else {
            charCount.style.color = 'var(--text-secondary)';
            this.classList.remove('is-invalid');
        }
    });

    // Валидация формы
    function validateForm() {
        const isValid = currentRating > 0 && comment.value.length <= 1000;
        submitBtn.disabled = !isValid;
        
        if (isValid) {
            submitBtn.innerHTML = '<i class="bi bi-send-fill me-2"></i>Оставить отзыв';
        } else {
            submitBtn.innerHTML = '<i class="bi bi-lock-fill me-2"></i>Выберите оценку';
        }
    }

    // Предотвращение двойной отправки
    form.addEventListener('submit', function(e) {
        if (submitBtn.disabled) {
            e.preventDefault();
            return;
        }
        
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Отправка...';
    });

    // Склонение числительных
    function declOfNum(number, titles) {
        const cases = [2, 0, 1, 1, 1, 2];
        return titles[(number % 100 > 4 && number % 100 < 20) ? 2 : cases[(number % 10 < 5) ? number % 10 : 5]];
    }

    // Инициализация toasts
    const toastElList = [].slice.call(document.querySelectorAll('.toast'));
    const toastList = toastElList.map(function(toastEl) {
        return new bootstrap.Toast(toastEl, { autohide: true, delay: 5000 });
    });

    // Автоматически скрывать сообщения через 5 секунд
    setTimeout(() => {
        toastList.forEach(toast => toast.hide());
    }, 5000);
});
