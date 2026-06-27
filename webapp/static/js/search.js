/**
 * Book Trader — Search functionality
 * Автопоиск по мере ввода + debounce
 */

document.addEventListener('DOMContentLoaded', function() {
    initLiveSearch();
    initSearchShortcuts();
    focusSearchAfterReload();
    initMobileFilters();
});

/**
 * Живой поиск с debounce (отправка через 400мс после остановки печати)
 */
function initLiveSearch() {
    const searchInput = document.getElementById('searchInput');
    const searchForm = document.querySelector('.bt-search-bar');

    if (!searchInput || !searchForm) return;

    let debounceTimer;

    searchInput.addEventListener('input', function() {
        clearTimeout(debounceTimer);

        const query = this.value.trim();

        // Если поле очищено — можно сразу сбросить
        if (query === '') {
            debounceTimer = setTimeout(() => {
                submitSearchForm(searchForm);
            }, 300);
            return;
        }

        // Debounce: отправляем форму через 600мс после остановки печати
        debounceTimer = setTimeout(() => {
            submitSearchForm(searchForm);
        }, 600);
    });

    // Отмена debounce при ручной отправке (Enter)
    searchInput.addEventListener('keydown', function(e) {
        if (e.key === 'Enter') {
            clearTimeout(debounceTimer);
        }
    });
}

function submitSearchForm(form) {
    const url = new URL(form.action || window.location.pathname, window.location.origin);
    const activeTab = document.querySelector('.bt-cat-link.active')?.dataset.cat
        || document.getElementById('mobileCatSelect')?.value
        || new URLSearchParams(window.location.search).get('tab');
    if (activeTab) {
        form.querySelectorAll('input[name="tab"]').forEach(input => {
            input.value = activeTab;
        });
    }

    const params = new URLSearchParams(new FormData(form));

    params.delete('page');
    params.delete('my_page');
    params.delete('rec_page');

    for (const [key, value] of Array.from(params.entries())) {
        if (String(value).trim() === '') {
            params.delete(key);
        }
    }

    const queryString = params.toString();
    window.location.href = queryString ? `${url.pathname}?${queryString}` : url.pathname;
}

function focusSearchAfterReload() {
    const params = new URLSearchParams(window.location.search);
    if (!params.has('q')) return;

    const searchInput = document.getElementById('searchInput');
    if (!searchInput) return;

    searchInput.focus();
    const cursorPosition = searchInput.value.length;
    searchInput.setSelectionRange(cursorPosition, cursorPosition);
}

function initMobileFilters() {
    const dropdown = document.querySelector('.bt-filter-dropdown');
    const toggle = document.querySelector('.bt-filter-toggle');
    if (!dropdown || !toggle) return;

    toggle.addEventListener('click', function() {
        const isOpen = dropdown.classList.toggle('is-open');
        toggle.setAttribute('aria-expanded', String(isOpen));
    });
}

/**
 * Горячая клавиша Ctrl/Cmd + K для фокуса на поиск
 */
function initSearchShortcuts() {
    document.addEventListener('keydown', function(e) {
        // Ctrl+K или Cmd+K
        if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
            e.preventDefault();
            const searchInput = document.getElementById('searchInput');
            if (searchInput) {
                searchInput.focus();
                searchInput.select();
            }
        }

        // Escape — сброс поиска если поле пустое, иначе очистить поле
        if (e.key === 'Escape') {
            const searchInput = document.getElementById('searchInput');
            if (searchInput && document.activeElement === searchInput) {
                if (searchInput.value.trim() === '') {
                    searchInput.blur();
                } else {
                    searchInput.value = '';
                    searchInput.dispatchEvent(new Event('input'));
                }
            }
        }
    });
}
