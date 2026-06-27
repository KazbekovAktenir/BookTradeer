// toast.js
document.addEventListener('DOMContentLoaded', () => {
    // Создаём контейнер для тостов
    const createToastContainer = () => {
        if (document.getElementById('toast-container')) return;

        const container = document.createElement('div');

        container.id = 'toast-container';
        container.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            z-index: 9999;
            display: flex;
            flex-direction: column;
            gap: 10px;
            pointer-events: none;
        `;
        document.body.appendChild(container);
    };

    // Добавляем CSS анимации
    const addStyles = () => {
        if (document.getElementById('toast-styles')) return;

        const style = document.createElement('style');
        style.id = 'toast-styles';
        style.textContent = `
            @keyframes slideIn {
                from { transform: translateX(100%); opacity: 0; }
                to { transform: translateX(0); opacity: 1; }
            }
            @keyframes slideOut {
                from { transform: translateX(0); opacity: 1; }
                to { transform: translateX(100%); opacity: 0; }
            }
            .toast {
                pointer-events: auto;
                min-width: 280px;
                max-width: 400px;
                padding: 16px 20px;
                border-radius: 10px;
                color: white;
                font-size: 14px;
                font-family: system-ui, -apple-system, sans-serif;
                box-shadow: 0 8px 24px rgba(0,0,0,0.2);
                display: flex;
                align-items: flex-start;
                justify-content: space-between;
                gap: 12px;
                animation: slideIn 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275);
            }
            .toast-close {
                cursor: pointer;
                font-size: 18px;
                line-height: 1;
                opacity: 0.7;
                transition: opacity 0.2s;
                background: none;
                border: none;
                color: inherit;
                padding: 0;
                margin: -4px -4px 0 0;
            }
            .toast-close:hover {
                opacity: 1;
            }
            .toast-error {
                background: linear-gradient(135deg, #e74c3c 0%, #c0392b 100%);
                border-left: 4px solid #a93226;
            }
            .toast-warning {
                background: linear-gradient(135deg, #f39c12 0%, #d68910 100%);
                border-left: 4px solid #b7950b;
                color: #fff;
            }
            .toast-success {
                background: linear-gradient(135deg, #27ae60 0%, #229954 100%);
                border-left: 4px solid #1e8449;
            }
            .toast-info {
                background: linear-gradient(135deg, #3498db 0%, #2980b9 100%);
                border-left: 4px solid #2471a3;
            }
        `;
        document.head.appendChild(style);
    };

    // Инициализация
    createToastContainer();
    addStyles();

    // Глобальная функция showToast
    window.showToast = (message, type = 'error', duration = 5000) => {
        const container = document.getElementById('toast-container');

        const colors = {
            error: 'toast-error',
            warning: 'toast-warning',
            success: 'toast-success',
            info: 'toast-info'
        };

        const toastClass = colors[type] || colors.error;

        const toast = document.createElement('div');
        toast.className = `toast ${toastClass}`;

        toast.innerHTML = `
            <span style="flex: 1; line-height: 1.5;">${message}</span>
            <button class="toast-close">×</button>
        `;

        // Закрытие по клику
        const closeBtn = toast.querySelector('.toast-close');
        closeBtn.onclick = () => removeToast(toast);

        // Автозакрытие
        let timeoutId;
        if (duration > 0) {
            timeoutId = setTimeout(() => removeToast(toast), duration);
        }

        // Пауза при наведении
        toast.addEventListener('mouseenter', () => clearTimeout(timeoutId));
        toast.addEventListener('mouseleave', () => {
            timeoutId = setTimeout(() => removeToast(toast), 2000);
        });

        container.appendChild(toast);
        console.log('toast clicked')
        return toast;
    };

    const removeToast = (toast) => {
        toast.style.animation = 'slideOut 0.3s ease forwards';
        setTimeout(() => {
            if (toast.parentNode) toast.remove();
        }, 300);
    };
});