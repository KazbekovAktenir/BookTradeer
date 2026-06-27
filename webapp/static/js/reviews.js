/**
 * Reviews Page JavaScript — BookSwap
 * Интерактивная форма отзыва с рейтингом звёздами
 */

document.addEventListener('DOMContentLoaded', function() {
    initStarRating();
    initCharCounter();
    initFormValidation();
});

/**
 * Инициализация интерактивного рейтинга звёздами
 */
function initStarRating() {
    const container = document.getElementById('starRating');
    const scoreInput = document.getElementById('scoreInput');
    const scoreText = document.getElementById('scoreText');
    const submitBtn = document.getElementById('submitBtn');

    if (!container) return;

    const stars = container.querySelectorAll('.star-btn');
    const scoreLabels = {
        1: 'Ужасно',
        2: 'Плохо',
        3: 'Нормально',
        4: 'Хорошо',
        5: 'Отлично'
    };

    let currentScore = 0;

    stars.forEach((star, index) => {
        const value = parseInt(star.dataset.value);

        // Hover — подсветка звёзд
        star.addEventListener('mouseenter', () => {
            highlightStars(index + 1);
            scoreText.textContent = scoreLabels[value];
        });

        // Click — выбор оценки
        star.addEventListener('click', () => {
            currentScore = value;
            scoreInput.value = value;
            selectStars(value);
            scoreText.textContent = scoreLabels[value];
            validateForm();
        });
    });

    // Mouse leave — сброс к выбранному значению
    container.addEventListener('mouseleave', () => {
        if (currentScore > 0) {
            selectStars(currentScore);
            scoreText.textContent = scoreLabels[currentScore];
        } else {
            resetStars();
            scoreText.textContent = '';
        }
    });

    function highlightStars(count) {
        stars.forEach((s, i) => {
            s.classList.toggle('hovered', i < count);
        });
    }

    function selectStars(count) {
        stars.forEach((s, i) => {
            s.classList.toggle('selected', i < count);
            s.classList.remove('hovered');
        });
    }

    function resetStars() {
        stars.forEach(s => {
            s.classList.remove('hovered', 'selected');
        });
    }

    /**
     * Проверка формы перед отправкой
     */
    function validateForm() {
        if (submitBtn) {
            submitBtn.disabled = currentScore === 0;
        }
    }
}

/**
 * Счётчик символов в текстовом поле
 */
function initCharCounter() {
    const textarea = document.getElementById('comment');
    const counter = document.getElementById('charCount');

    if (!textarea || !counter) return;

    const updateCounter = () => {
        const length = textarea.value.length;
        counter.textContent = length;

        // Визуальное предупреждение при приближении к лимиту
        if (length > 900) {
            counter.style.color = 'var(--danger-color)';
        } else if (length > 700) {
            counter.style.color = 'var(--warning-color)';
        } else {
            counter.style.color = 'var(--text-secondary)';
        }
    };

    textarea.addEventListener('input', updateCounter);
    updateCounter();
}

/**
 * Валидация формы перед отправкой
 */
function initFormValidation() {
    const form = document.getElementById('reviewForm');
    const scoreInput = document.getElementById('scoreInput');

    if (!form) return;

    form.addEventListener('submit', function(e) {
        const score = parseInt(scoreInput.value);

        if (!score || score < 1 || score > 5) {
            e.preventDefault();
            showNotification('Пожалуйста, выберите оценку от 1 до 5 звёзд', 'error');
            return false;
        }
    });
}

/**
 * Показать уведомление (можно заменить на toast-библиотеку)
 */
function showNotification(message, type = 'info') {
    // Удаляем предыдущие уведомления
    const existing = document.querySelector('.review-notification');
    if (existing) existing.remove();

    const notification = document.createElement('div');
    notification.className = `review-notification review-notification--${type}`;
    notification.textContent = message;

    // Стили уведомления
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        left: 50%;
        transform: translateX(-50%);
        padding: 14px 28px;
        border-radius: 12px;
        font-size: 14px;
        font-weight: 500;
        z-index: 10000;
        animation: slideDown 0.3s ease;
        box-shadow: 0 10px 25px rgba(0,0,0,0.15);
        ${type === 'error' 
            ? 'background: #fef2f2; color: #dc2626; border: 1px solid #fecaca;' 
            : 'background: #f0fdf4; color: #16a34a; border: 1px solid #bbf7d0;'
        }
    `;

    document.body.appendChild(notification);

    setTimeout(() => {
        notification.style.animation = 'slideUp 0.3s ease forwards';
        setTimeout(() => notification.remove(), 300);
    }, 4000);
}

// Добавляем keyframes для уведомлений
const style = document.createElement('style');
style.textContent = `
    @keyframes slideDown {
        from { opacity: 0; transform: translateX(-50%) translateY(-20px); }
        to { opacity: 1; transform: translateX(-50%) translateY(0); }
    }
    @keyframes slideUp {
        from { opacity: 1; transform: translateX(-50%) translateY(0); }
        to { opacity: 0; transform: translateX(-50%) translateY(-20px); }
    }
`;
document.head.appendChild(style);
