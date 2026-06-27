function openExchangeModal() {
    document.getElementById('exchangeModal').classList.add('active');
    document.body.style.overflow = 'hidden';
}

function closeExchangeModal() {
    document.getElementById('exchangeModal').classList.remove('active');
    document.body.style.overflow = '';
}

function toggleOfferedBook(transferType) {
    const offeredBookGroup = document.getElementById('offeredBookGroup');
    if (!offeredBookGroup) return;
    const select = offeredBookGroup.querySelector('select[name="offered_book"]');
    
    if (transferType === 'gift' || transferType === 'sale') {
        offeredBookGroup.style.display = 'none';
        if (select) {
            select.value = '';
            select.required = false;
        }
    } else {
        offeredBookGroup.style.display = 'block';
        if (select) {
            select.required = transferType === 'exchange';
        }
    }
}

// Инициализация при загрузке страницы
document.addEventListener('DOMContentLoaded', function() {
    const proposalTypeSelect = document.querySelector('select[name="proposal_type"]');
    if (proposalTypeSelect) {
        toggleOfferedBook(proposalTypeSelect.value);
    }
});

// Закрытие по клику вне модалки
document.getElementById('exchangeModal')?.addEventListener('click', function (e) {
    if (e.target === this) closeExchangeModal();
});

// AJAX отправка формы
document.getElementById('exchangeForm')?.addEventListener('submit', async function (e) {
    e.preventDefault();
    const proposalType = this.querySelector('select[name="proposal_type"]')?.value;
    const offeredBook = this.querySelector('select[name="offered_book"]')?.value;

    if (proposalType === 'exchange' && !offeredBook) {
        showToast('Для обмена выберите вашу книгу', 'warning');
        return;
    }

    const formData = new FormData(this);

    try {
        const response = await fetch(this.action, {
            method: 'POST',
            body: formData,
            headers: {
                'X-CSRFToken': formData.get('csrfmiddlewaretoken'),
                'X-Requested-With': 'XMLHttpRequest'
            }
        });

        const result = await response.json();

        if (response.ok) {
            showToast('Предложение отправлено!', 'success');
            closeExchangeModal();
        } else {
            showToast(result.message || 'Ошибка', 'error');
        }
    } catch (err) {
        showToast('Ошибка сети', 'error');
    }
});
