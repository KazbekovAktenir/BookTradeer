// ==========================================
// Digital Library - Main JavaScript
// ==========================================

document.addEventListener('DOMContentLoaded', () => {
    initToastSystem();
    initNavbar();
});

// ==========================================
// TOAST SYSTEM (уведомления)
// ==========================================

function initToastSystem() {
    // Создаём контейнер для тостов если его нет
    if (!document.getElementById('km-toast-container')) {
        const container = document.createElement('div');
        container.id = 'km-toast-container';
        container.style.cssText = `
            position: fixed;
            top: 80px;
            right: 20px;
            z-index: 9999;
            display: flex;
            flex-direction: column;
            gap: 10px;
            pointer-events: none;
        `;
        document.body.appendChild(container);
    }

    // Добавляем стили для тостов
    if (!document.getElementById('km-toast-styles')) {
        const style = document.createElement('style');
        style.id = 'km-toast-styles';
        style.textContent = `
            @keyframes km-slideIn {
                from { transform: translateX(100%); opacity: 0; }
                to { transform: translateX(0); opacity: 1; }
            }
            @keyframes km-slideOut {
                from { transform: translateX(0); opacity: 1; }
                to { transform: translateX(100%); opacity: 0; }
            }
            .km-toast {
                pointer-events: auto;
                min-width: 300px;
                max-width: 400px;
                padding: 16px 20px;
                border-radius: 12px;
                color: white;
                font-size: 14px;
                font-family: system-ui, -apple-system, sans-serif;
                box-shadow: 0 8px 24px rgba(0,0,0,0.2);
                display: flex;
                align-items: flex-start;
                justify-content: space-between;
                gap: 12px;
                animation: km-slideIn 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275);
                border-left: 4px solid;
            }
            .km-toast-close {
                cursor: pointer;
                font-size: 20px;
                line-height: 1;
                opacity: 0.7;
                transition: opacity 0.2s;
                background: none;
                border: none;
                color: inherit;
                padding: 0;
                margin: -4px -4px 0 0;
            }
            .km-toast-close:hover { opacity: 1; }
            
            /* Типы тостов */
            .km-toast-error {
                background: linear-gradient(135deg, #e74c3c 0%, #c0392b 100%);
                border-left-color: #a93226;
            }
            .km-toast-warning {
                background: linear-gradient(135deg, #f39c12 0%, #d68910 100%);
                border-left-color: #b7950b;
            }
            .km-toast-success {
                background: linear-gradient(135deg, #27ae60 0%, #229954 100%);
                border-left-color: #1e8449;
            }
            .km-toast-info {
                background: linear-gradient(135deg, #3498db 0%, #2980b9 100%);
                border-left-color: #2471a3;
            }
        `;
        document.head.appendChild(style);
    }
}

/**
 * Показать Toast уведомление
 * @param {string} message - Текст сообщения
 * @param {string} type - Тип: 'error' | 'warning' | 'success' | 'info'
 * @param {number} duration - Длительность в мс (0 = не закрывать автоматически)
 */
function showToast(message, type = 'error', duration = 5000) {
    const container = document.getElementById('km-toast-container');

    const types = {
        error: 'km-toast-error',
        warning: 'km-toast-warning',
        success: 'km-toast-success',
        info: 'km-toast-info'
    };

    const toastClass = types[type] || types.error;

    const toast = document.createElement('div');
    toast.className = `km-toast ${toastClass}`;

    // Иконки для разных типов
    const icons = {
        error: '⚠️',
        warning: '⚡',
        success: '✅',
        info: 'ℹ️'
    };

    toast.innerHTML = `
        <span style="flex: 1; line-height: 1.5;">
            <span style="margin-right: 8px;">${icons[type] || '🔔'}</span>
            ${message}
        </span>
        <button class="km-toast-close">×</button>
    `;

    // Закрытие по клику
    const closeBtn = toast.querySelector('.km-toast-close');
    closeBtn.onclick = () => removeToast(toast);

    // Автозакрытие
    let timeoutId;
    if (duration > 0) {
        timeoutId = setTimeout(() => removeToast(toast), duration);
    }

    // Пауза при наведении
    toast.addEventListener('mouseenter', () => clearTimeout(timeoutId));
    toast.addEventListener('mouseleave', () => {
        if (duration > 0) {
            timeoutId = setTimeout(() => removeToast(toast), 2000);
        }
    });

    container.appendChild(toast);
    return toast;
}

function removeToast(toast) {
    toast.style.animation = 'km-slideOut 0.3s ease forwards';
    setTimeout(() => {
        if (toast.parentNode) toast.remove();
    }, 300);
}

// ==========================================
// NAVBAR
// ==========================================

function initNavbar() {
    // Мобильное меню (если нужно)
    const navbar = document.querySelector('.km-navbar');
    if (!navbar) return;

    // Добавляем подсветку активной ссылки
    const currentPath = window.location.pathname;
    navbar.querySelectorAll('.km-navbar-link').forEach(link => {
        if (link.getAttribute('href') === currentPath) {
            link.style.background = 'rgba(255,255,255,0.2)';
        }
    });
}

// ==========================================
// УТИЛИТЫ
// ==========================================

/**
 * Дебounce для поиска
 */
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

/**
 * Форматирование даты
 */
function formatDate(date) {
    return new Date(date).toLocaleDateString('ru-RU', {
        day: 'numeric',
        month: 'long',
        year: 'numeric'
    });
}

/**
 * Проверка email
 */
function isValidEmail(email) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

/**
 * Получить CSRF токен из cookie
 */
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// ==========================================
// API HELPERS
// ==========================================

/**
 * Отправить POST запрос с FormData
 */
async function postForm(url, formData) {
    const response = await fetch(url, {
        method: 'POST',
        body: formData,
        headers: {
            'X-CSRFToken': getCookie('csrftoken'),
            'X-Requested-With': 'XMLHttpRequest'
        }
    });
    return response;
}

/**
 * Отправить JSON POST запрос
 */
async function postJSON(url, data) {
    const response = await fetch(url, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken'),
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: JSON.stringify(data)
    });
    return response;
}

// Экспорт для использования в других скриптах
window.showToast = showToast;
window.debounce = debounce;
window.formatDate = formatDate;
window.isValidEmail = isValidEmail;
window.getCookie = getCookie;
window.postForm = postForm;
window.postJSON = postJSON;