
// Загрузка тегов с сервера
let allTags = [];
let selectedTagIds = new Set();
async function loadTags() {
    try {
        const response = await fetch('/api/tags/');
        const data = await response.json();
        allTags = [...data.genres, ...data.themes, ...data.features];

        renderTags('genreTags', data.genres);
        renderTags('themeTags', data.themes);
        renderTags('featureTags', data.features);
    } catch (error) {
        console.error('Ошибка загрузки тегов:', error);
    }
}

function renderTags(containerId, tags) {
    const container = document.getElementById(containerId);
    if (!container) return;

    container.innerHTML = tags.map(tag => `
        <span class="bt-tag ${tag.is_adult ? 'adult' : ''} ${tag.color}" 
              data-id="${tag.id}" 
              onclick="toggleTag(${tag.id}, '${tag.name}', ${tag.is_adult})">
            ${tag.is_adult ? '' : ''}${tag.name}
        </span>
    `).join('');
}

function toggleTag(id, name, isAdult) {
    const input = document.getElementById('tagsInput');
    const selectedContainer = document.getElementById('selectedTags');

    if (selectedTagIds.has(id)) {
        // Удаляем
        selectedTagIds.delete(id);
        const tagEl = selectedContainer.querySelector(`[data-id="${id}"]`);
        if (tagEl) tagEl.remove();

        // Убираем active у доступного тега
        document.querySelectorAll(`.bt-tag[data-id="${id}"]`).forEach(el => {
            el.classList.remove('active');
        });
    } else {
        // Добавляем
        selectedTagIds.add(id);

        const tagEl = document.createElement('span');
        tagEl.className = 'bt-tag bt-tag-selected';
        tagEl.setAttribute('data-id', id);
        tagEl.innerHTML = `
            ${name}
            <button type="button" class="bt-tag-remove" onclick="toggleTag(${id}, '${name}', ${isAdult})">×</button>
        `;
        selectedContainer.appendChild(tagEl);

        // Добавляем active у доступного тега
        document.querySelectorAll(`.bt-tag[data-id="${id}"]`).forEach(el => {
            el.classList.add('active');
        });
    }

    // Обновляем скрытое поле
    input.value = Array.from(selectedTagIds).join(',');
    console.log(selectedTagIds);
}

// Инициализация
document.addEventListener('DOMContentLoaded', function () {
    loadTags();

    // Загружаем уже выбранные теги (при редактировании)
    const existingTags = document.querySelectorAll('#selectedTags .bt-tag-selected');
    existingTags.forEach(tag => {
        selectedTagIds.add(tag.getAttribute('data-id'));
    });
});
const form = document.getElementById('bookForm');

// Превью обложки
const coverInput = document.querySelector('input[name="cover_image"]');
const coverPreview = document.getElementById('coverPreview');

if (coverInput) {
    coverInput.addEventListener('change', function (e) {
        const file = e.target.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onload = function (e) {
                coverPreview.innerHTML = `<img src="${e.target.result}" alt="Превью">`;
            };
            reader.readAsDataURL(file);
        }
    });
}

const bookFileInput = document.querySelector('input[name="book_file"]');
const bookFilePreview = document.getElementById('bookFilePreview');

if (bookFileInput && bookFilePreview) {
    bookFileInput.addEventListener('change', function (e) {
        const file = e.target.files[0];
        bookFilePreview.innerHTML = file
            ? `<span class="bt-file-placeholder">📄 ${file.name}</span>`
            : '<span class="bt-file-placeholder">📄 TXT, HTML, PDF или FB2</span>';
    });
}

// Подсказка по состоянию
const conditionSelect = document.querySelector('select[name="condition"]');
const conditionHint = document.getElementById('conditionHint');

const conditionTexts = {
    5: ['condition-5', 'Новая — не читалась, идеальное состояние'],
    4: ['condition-4', 'Отличное — минимальный износ'],
    3: ['condition-3', 'Хорошее — незначительный износ'],
    2: ['condition-2', 'Удовлетворительное — видимый износ'],
    1: ['condition-1', 'Плохое — существенные повреждения']
};

if (conditionSelect) {
    conditionSelect.addEventListener('change', function () {
        const info = conditionTexts[this.value];
        if (info) {
            conditionHint.innerHTML = `
                    <span class="bt-condition-dot ${info[0]}"></span>
                    <span>${info[1]}</span>
                `;
        }
    });
}

// Чек-лист заполнения
const checklist = document.getElementById('checklist');
const fields = ['title', 'author', 'condition', 'transfer_type'];

fields.forEach(field => {
    const input = document.querySelector(`[name="${field}"]`);
    if (input) {
        input.addEventListener('input', updateChecklist);
    }
});

function updateChecklist() {
    fields.forEach(field => {
        const input = document.querySelector(`[name="${field}"]`);
        const item = checklist.querySelector(`[data-field="${field}"]`);
        if (input && item) {
            if (input.value.trim()) {
                item.style.opacity = '1';
                item.style.color = '#27ae60';
            } else {
                item.style.opacity = '0.5';
                item.style.color = '#868e96';
            }
        }
    });
}

// Отправка формы
form.addEventListener('submit', async function (e) {
    e.preventDefault();

    const formData = new FormData(form);
    console.log(selectedTagIds)
    try {
        const response = await fetch(form.action, {
            method: 'POST',
            body: formData,
            headers: {
                'X-CSRFToken': formData.get('csrfmiddlewaretoken'),
                'X-Requested-With': 'XMLHttpRequest'
            }
        });

        const result = await response.json();

        if (response.ok && result.status === 'success') {
            showToast(result.message, 'success');
            setTimeout(() => {
                window.location.href = result.redirect;
            }, 1000);
        } else {
            if (result.errors) {
                for (const field in result.errors) {
                    const input = document.querySelector(`[name="${field}"]`);
                    if (input) {
                        input.classList.add('bt-input-error');
                        const error = document.createElement('span');
                        error.className = 'bt-error';
                        error.textContent = result.errors[field][0];
                        input.parentNode.appendChild(error);
                    }
                }
                console.log(result.errors)
                console.log('I m here')
                showToast('Проверьте поля формы', 'warning');
            }
        }
    } catch (error) {
        showToast('Ошибка сети', 'error');
    }
});
