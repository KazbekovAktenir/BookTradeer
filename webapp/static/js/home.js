
function execute() {
    const bookList = document.getElementById('bookList');
    const preview = document.getElementById('previewPanel');
    let currentActiveBookId = null;
    if (!bookList || !preview) {
        console.warn('bookList или preview не найдены');
        return;
    }

    // Находим все возможные контейнеры списков
    const lists = document.querySelectorAll('#bookList, #recommendationsList, #MyBookList');

    function escapeHtml(value) {
        const div = document.createElement('div');
        div.textContent = value || '';
        return div.innerHTML;
    }

    const handleMouseOver = function (e) {
        // Ищем ближайший элемент книги
        const item = e.target.closest('.bt-item');
        if (!item) return;

        const bookId = item.dataset.book;

        // КРИТИЧЕСКАЯ ПРОВЕРКА: если эта книга уже отображается, ничего не делаем
        if (currentActiveBookId === bookId) return;

        // Если это новая книга, обновляем ID и перерисовываем
        currentActiveBookId = bookId;

        // Находим текущий активный список (в котором произошло событие)
        const currentList = item.closest('.bt-books-list'); // Убедись, что у списков есть этот класс

        // Убираем active у всех элементов только в этом списке
        currentList.querySelectorAll('.bt-item').forEach(i => i.classList.remove('active'));
        item.classList.add('active');

        // --- Сбор данных (твой существующий код) ---
        const nameEl = item.querySelector('.bt-name');
        const authorEl = item.querySelector('.bt-author');
        const ownerEl = item.querySelector('.book_owner');
        const tags = item.querySelectorAll('.bt-tag-mini');
        const conditionDot = item.querySelector('.bt-condition-dot');
        

        const name = nameEl ? nameEl.textContent : '';
        const author = authorEl ? authorEl.textContent : '';
        const owner = ownerEl ? ownerEl.textContent : 'unknown';
        const description = item.dataset.description || '';
        const transferType = item.dataset.transferType || '';
        const createdAt = item.dataset.createdAt || '';
        const price = item.dataset.price || '';
        
        // Извлекаем цифру состояния из класса
        const conditionMatch = conditionDot ? conditionDot.className.match(/condition-(\d)/) : null;
        const condition = conditionMatch ? conditionMatch[1] : '';

        const conditionText = {
            5: 'Новая', 4: 'Отличное', 3: 'Хорошее',
            2: 'Удовлетворительное', 1: 'Плохое'
        }[condition] || '';

        let tagsHtml = '';
        tags.forEach(tag => {
            const isAdult = tag.classList.contains('adult');
            tagsHtml += `<span class="bt-tag-preview ${isAdult ? 'adult' : ''}">${escapeHtml(tag.textContent)}</span>`;
        });

        // --- Отрисовка превью ---
        if (window.innerWidth > 991) {
            const detailUrl = `/book/${bookId}/`;
            const priceHtml = price ? `
                        <div class="bt-preview-price-block">
                            <span class="bt-label">Цена</span>
                            <div class="bt-preview-price">${escapeHtml(price)}</div>
                        </div>` : '';
            
            // Используем переменную preview (она должна быть объявлена выше в коде)
            preview.innerHTML = `
                <div class="bt-card">
                    <div class="bt-card-header">
                        <div class="bt-preview-tags">${tagsHtml}</div>
                        <div class="bt-condition-badge condition-${condition}">
                            <span class="bt-condition-dot"></span>
                            <span class="bt-condition-label">${conditionText}</span>
                        </div>
                    </div>
                    <div class="bt-card-body">
                        <h2 class="bt-card-title">${escapeHtml(name)}</h2>
                        <p class="bt-card-author"><span class="bt-label">Автор:</span> ${escapeHtml(author)}</p>
                        <p class="bt-preview-description">${escapeHtml(description)}</p>
                        <div class="bt-card-info bt-preview-info-grid">
                            <div class="bt-info-item">
                                <span class="bt-label">Владелец</span>
                                <span class="bt-value">${escapeHtml(owner)}</span>
                            </div>
                            <div class="bt-info-item">
                                <span class="bt-label">Передача</span>
                                <span class="bt-value">${escapeHtml(transferType)}</span>
                            </div>
                            <div class="bt-info-item">
                                <span class="bt-label">Добавлена</span>
                                <span class="bt-value">${escapeHtml(createdAt)}</span>
                            </div>
                        </div>
                    </div>
                    <div class="bt-card-footer">
                        ${priceHtml}
                        <a href="${detailUrl}" class="bt-add-btn">Подробнее</a>
                    </div>
                </div>`;
        }
    };

    // Вешаем обработчик на все списки
    lists.forEach(list => {
        list.addEventListener('mouseover', handleMouseOver);
        // Обработка клика на книгу (переход на детальную страницу)
        list.addEventListener('click', function (e) {
            // Если клик по кнопке "Подробнее" — не обрабатываем (переход уже по ссылке)
            if (e.target.closest('.bt-add-btn')) {
                return;
            }            
            const item = e.target.closest('.bt-item');
            if (!item) return;

            const bookId = item.dataset.book;
            window.location.href = `/book/${bookId}/`;
        
        });
    });

    // Находим контейнер, где лежат все списки
    const mainContainer = document.querySelector('.bt-content'); 
    const emptyPreviewHtml = `
        <div class="bt-preview-empty">
            <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path>
                <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path>
            </svg>
            <p>Наведите на книгу<br>для просмотра деталей</p>
        </div>`;

    mainContainer.addEventListener('mouseleave', () => {
        currentActiveBookId = null; // Сбрасываем ID
        // Можно вернуть "пустое" состояние превью здесь
        preview.innerHTML = emptyPreviewHtml;
    });
    
        // Переключение между списками
    function switchBookCategory(cat) {
        document.querySelectorAll('[data-active-tab-input]').forEach(input => {
            input.value = cat;
        });

        const url = new URL(window.location.href);
        url.searchParams.set('tab', cat);
        url.searchParams.delete('page');
        url.searchParams.delete('my_page');
        url.searchParams.delete('rec_page');
        const queryString = url.searchParams.toString();
        window.history.replaceState({}, '', queryString ? `${url.pathname}?${queryString}` : url.pathname);

        document.querySelectorAll('.bt-cat-link').forEach(link => {
            link.classList.toggle('active', link.dataset.cat === cat);
        });

        const mobileCatSelect = document.getElementById('mobileCatSelect');
        if (mobileCatSelect && mobileCatSelect.value !== cat) {
            mobileCatSelect.value = cat;
        }

        document.getElementById('bookList').classList.add('bt-hidden');
        document.getElementById('recommendationsList').classList.add('bt-hidden');
        document.getElementById('MyBookList').classList.add('bt-hidden');

        if (cat === 'recomendation') {
            document.getElementById('recommendationsList').classList.remove('bt-hidden');
        } else if (cat === 'my-book') {
            document.getElementById('MyBookList').classList.remove('bt-hidden');
        } else {
            document.getElementById('bookList').classList.remove('bt-hidden');
        }

        currentActiveBookId = null;
        preview.innerHTML = emptyPreviewHtml;
    }

    document.querySelectorAll('.bt-cat-link').forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            switchBookCategory(link.dataset.cat);
        });
    });

    const mobileCatSelect = document.getElementById('mobileCatSelect');
    if (mobileCatSelect) {
        mobileCatSelect.addEventListener('change', () => {
            switchBookCategory(mobileCatSelect.value);
        });
    }
    
}

function excute_chat() {
    let currentProposalId = null;
    let ws = null;
    let reconnectAttempts = 0;
    const maxReconnectAttempts = 5;
    const currentUserId = JSON.parse(document.getElementById('user-id-data').textContent);    
    
    const chatMessages = document.getElementById('chatMessages');
    const chatMessageInput = document.getElementById('chatMessageInput');
    const chatSendBtn = document.getElementById('chatSendBtn');
    const chatConnectionStatus = document.getElementById('chatConnectionStatus');
    const chatEmptyState = document.getElementById('chatEmptyState');
    const chatActive = document.getElementById('chatActive');
    const exchangesList = document.getElementById('exchangesList');
    let currentLoadId = 0;  
    window.openChat = function(element) {

        
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.close();
            ws = null;
        }
        
        // Сбрасываем счётчик переподключений
        reconnectAttempts = 0;

        const proposalId = element.getAttribute('data-proposal-id');        
        currentProposalId = proposalId;
        setCardNotificationCount(element, 0);
        if (window.BookTraderNotifications) {
            window.BookTraderNotifications.updateBadge();
        }
        if (window.innerWidth < 768) {
            exchangesList.classList.add('mobile-hidden');
            document.getElementById('chatPanel').classList.add('mobile-full');
        }
        
        chatEmptyState.style.display = 'none';
        chatActive.style.display = 'flex';
        
        document.querySelectorAll('.exchange-card').forEach(card => {
            card.classList.remove('active');
            if (parseInt(card.dataset.proposalId) == proposalId) {
                card.classList.add('active');
                updateChatHeader(card);
            }
        });
        chatMessages.innerHTML = '';
        const thisLoadId = ++currentLoadId;
        loadChatHistory(proposalId,thisLoadId);
        connectWebSocket(proposalId);
    };
    
    window.showExchangesList = function() {
        exchangesList.classList.remove('mobile-hidden');
        document.getElementById('chatPanel').classList.remove('mobile-full');
        chatEmptyState.style.display = 'flex';
        chatActive.style.display = 'none';
        currentProposalId = null;
        if (ws) { ws.close(); ws = null; }
    };
    
    function updateChatHeader(card) {
        document.getElementById('chatPartnerName').textContent = card.querySelector('.partner-name').textContent;

        document.getElementById('chatPartnerAvatar').src = card.querySelector('.partner-avatar img').src;
        document.getElementById('chatProposalStatus').textContent = card.querySelector('.exchange-status-badge').textContent;        
        
    }
    
    async function loadChatHistory(proposalId,loadId) {
        try {
            const response = await fetch(`/api/chat/${proposalId}/history/`);
            const data = await response.json();
            
            // Проверяем, что это всё ещё актуальный запрос
            if (loadId !== currentLoadId) {
                return;
            }
            
            renderMessages(data.messages);
        } catch (error) {
            console.error('Error loading history:', error);
        }
    }
    
    function renderMessages(messages) {
        messages.forEach(msg => {
            const div = document.createElement('div');
            const isOwn = msg.sender.id == currentUserId;
            const isSystem = msg.is_system;
            
            div.className = `chat-message ${isSystem ? 'chat-message-system' : (isOwn ? 'chat-message-own' : 'chat-message-other')}`;
            
            let html = '';
            if (!isSystem) {
                html += `<div class="message-author">${escapeHtml(msg.sender.username)}</div>`;
            }
            html += `<div class="message-text">${escapeHtml(msg.text).replace(/\n/g, '<br>')}</div>`;
            
            const date = new Date(msg.timestamp);
            const timeStr = date.toLocaleString('ru-RU', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' });
            html += `<div class="message-time">${timeStr}</div>`;
            
            div.innerHTML = html;
            chatMessages.appendChild(div);
        });
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }
    
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    function setCardNotificationCount(card, count) {
        if (!card) return;

        const safeCount = Math.max(0, parseInt(count || 0, 10));
        card.dataset.notificationCount = safeCount;

        let badge = card.querySelector('.unread-badge');
        if (safeCount > 0) {
            if (!badge) {
                badge = document.createElement('span');
                badge.className = 'unread-badge';
                const meta = card.querySelector('.exchange-meta');
                if (meta) meta.appendChild(badge);
            }
            badge.textContent = safeCount;
        } else if (badge) {
            badge.remove();
        }
    }

    window.BookTraderChat = {
        getCurrentProposalId() {
            return currentProposalId;
        },
        isOpen(proposalId) {
            return String(currentProposalId) === String(proposalId);
        }
    };
    
    function connectWebSocket(proposalId) {
        if (ws) {
            ws.onclose = null;  // ← убираем обработчик реконнекта!
            ws.close();
            ws = null;
        }
        reconnectAttempts = 0;
        const proposalId_str = parseInt(proposalId, 10);  
        const wsScheme = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        ws = new WebSocket(`${wsScheme}//${window.location.host}/ws/chat/${proposalId_str}/`);
        ws.onopen = function() {
            updateConnectionStatus('connected', 'Подключено');
            reconnectAttempts = 0;
        };
        
        ws.onmessage = function(event) {
            const data = JSON.parse(event.data);
            const div = document.createElement('div');
            const isOwn = data.sender.id == currentUserId;
            
            div.className = `chat-message ${isOwn ? 'chat-message-own' : 'chat-message-other'}`;
            div.innerHTML = `
                <div class="message-author">${escapeHtml(data.sender.username)}</div>
                <div class="message-text">${escapeHtml(data.text).replace(/\n/g, '<br>')}</div>
                <div class="message-time">${new Date().toLocaleString('ru-RU', { hour: '2-digit', minute: '2-digit' })}</div>
            `;
            chatMessages.appendChild(div);
            chatMessages.scrollTop = chatMessages.scrollHeight;
        };
        
        ws.onclose = function(event) {
        // Проверяем, что это НЕ намеренное закрытие при смене чата
            if (!event.wasClean && reconnectAttempts < maxReconnectAttempts && currentProposalId === proposalId) {
                reconnectAttempts++;
                setTimeout(() => connectWebSocket(proposalId), 3000);
            }
    };
    }
    
    function updateConnectionStatus(status, text) {
        const dot = chatConnectionStatus.querySelector('.status-dot');
        const statusText = chatConnectionStatus.querySelector('.status-text');
        dot.className = 'status-dot ' + status;
        statusText.textContent = text;
    }
    
    function sendMessage() {
        const text = chatMessageInput.value.trim();
        if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;
        ws.send(JSON.stringify({ message: text }));
        chatMessageInput.value = '';
        chatMessageInput.focus();
    }
    
    chatSendBtn.addEventListener('click', sendMessage);
    chatMessageInput.addEventListener('keydown', function(e) {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });
    
    chatMessageInput.addEventListener('input', function() {
        this.style.height = 'auto';
        this.style.height = Math.min(this.scrollHeight, 120) + 'px';
    });
    
    window.addEventListener('resize', function() {
        if (window.innerWidth >= 768) {
            exchangesList.classList.remove('mobile-hidden');
            document.getElementById('chatPanel').classList.remove('mobile-full');
        }
    });
};



function execute_exchange(){
    // Глобальные переменные
    let userWs = null;
    let reconnectAttempts = 0;
    const maxReconnectAttempts = 5;
    // Подключение к персональному WebSocket
    function connectUserWebSocket() {
        const userData = document.getElementById('userWsData');
        if (!userData) return;
        
        const userId = userData.dataset.userId;
        if (userWs) {
            userWs.onclose = null;
            userWs.close();
            userWs = null;
        }
        
        reconnectAttempts = 0;
        
        const wsScheme = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        userWs = new WebSocket(`${wsScheme}//${window.location.host}/ws/user/`);
        
        userWs.onopen = function() {
          
            reconnectAttempts = 0;
        };
        
        userWs.onmessage = function(event) {
          
            const data = JSON.parse(event.data);
            
            handleExchangeEvent(data);
        };
        
        userWs.onclose = function(event) {        
            if (reconnectAttempts < maxReconnectAttempts) {
                reconnectAttempts++;
                setTimeout(connectUserWebSocket, 3000);
            }
        };
    }

    function updateChatHeaderFromData(data) {
        const statusBadge = document.getElementById('chatProposalStatus');
        if (!statusBadge) return;
        
        const statusText = {
            'pending': 'Ожидает',
            'accepted': 'Принят',
            'rejected': 'Отклонён',
            'completed': 'Завершён'
        }[data.status] || data.status;
        
        statusBadge.textContent = statusText;
        statusBadge.className = 'proposal-status-small status-' + data.status;
    }

    function getNotificationCount(card) {
        return parseInt(card?.dataset.notificationCount || '0', 10) || 0;
    }

    function setCardNotificationCount(card, count) {
        if (!card) return;

        const safeCount = Math.max(0, parseInt(count || 0, 10));
        card.dataset.notificationCount = safeCount;

        let badge = card.querySelector('.unread-badge');
        if (safeCount > 0) {
            if (!badge) {
                badge = document.createElement('span');
                badge.className = 'unread-badge';
                const meta = card.querySelector('.exchange-meta');
                if (meta) meta.appendChild(badge);
            }
            badge.textContent = safeCount;
        } else if (badge) {
            badge.remove();
        }
    }

    function updateNotificationBadge() {
        const total = Array.from(document.querySelectorAll('.exchange-card'))
            .reduce((sum, card) => sum + getNotificationCount(card), 0);
        const badge = document.getElementById('exchangesBadge');
        if (badge) {
            badge.textContent = total;
            badge.style.display = total > 0 ? 'inline-flex' : 'none';
        }
    }

    function bumpCardNotification(proposalId, amount = 1) {
        const card = document.querySelector(`.exchange-card[data-proposal-id="${proposalId}"]`);
        if (!card) return;
        setCardNotificationCount(card, getNotificationCount(card) + amount);
        updateNotificationBadge();
    }

    window.BookTraderNotifications = {
        updateBadge: updateNotificationBadge,
        setCardCount: setCardNotificationCount,
        bumpCard: bumpCardNotification
    };

    // Обработчик входящих событий
    function handleExchangeEvent(data) {        
        switch(data.type) {
            case 'exchange_created':
                // Новый обмен создан
                addExchangeCard(data.data);
                markExchangeCreated(data.data);
                showToast('Новое предложение обмена', `Пользователь ${data.data.sender_name} хочет обменяться`);
                break;
                
            case 'exchange_status_changed':
                // Обновление статуса существующего обмена
                if (!document.querySelector(`.exchange-card[data-proposal-id="${data.data.proposal_id}"]`)) {
                    addExchangeCard(data.data);
                }
                updateExchangeStatus(data.data.proposal_id, data.data.status);
                bumpCardNotification(data.data.proposal_id);
                showToast('\u0421\u0442\u0430\u0442\u0443\u0441 \u043e\u0431\u043c\u0435\u043d\u0430 \u0438\u0437\u043c\u0435\u043d\u0435\u043d', `\u041d\u043e\u0432\u044b\u0439 \u0441\u0442\u0430\u0442\u0443\u0441: ${data.data.status_display || data.data.status}`);
                
                // Если модалка открыта и это текущий обмен — обновляем заголовок
                const modal = document.getElementById('exchangesModal');
                if (modal.classList.contains('show')) {
                    const activeCard = document.querySelector('.exchange-card.active');
                    if (activeCard && activeCard.dataset.proposalId == data.data.proposal_id) {
                        updateChatHeaderFromData(data.data);
                    }
                }
                
                // Обновляем бейдж
                updateNotificationBadge();
                break;
                
            case 'new_message':
                // Новое сообщение в чате (если открыт)
                if (!window.BookTraderChat || !window.BookTraderChat.isOpen(data.data.proposal_id)) {
                    // Добавляем сообщение в текущий чат
                    bumpCardNotification(data.data.proposal_id);
                }
                showToast('\u041d\u043e\u0432\u043e\u0435 \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\u0435', `${data.data.sender_name}: ${data.data.text}`);
                break;

            case 'review_received':
                bumpCardNotification(data.data.proposal_id);
                showToast('\u041d\u043e\u0432\u044b\u0439 \u043e\u0442\u0437\u044b\u0432', `${data.data.author_name} \u043e\u0441\u0442\u0430\u0432\u0438\u043b(\u0430) \u043e\u0442\u0437\u044b\u0432: ${data.data.score}/5`);
                break;
        }
    }

    function markExchangeCreated(proposal) {
        const userData = document.getElementById('userWsData');
        const currentUserId = userData ? parseInt(userData.dataset.userId, 10) : null;
        if (currentUserId && proposal.receiver_id === currentUserId) {
            bumpCardNotification(proposal.proposal_id);
        } else {
            updateNotificationBadge();
        }
    }

    function addExchangeCard(proposal) {
        const list = document.getElementById('exchangesList');
        const existingCard = document.querySelector(`.exchange-card[data-proposal-id="${proposal.proposal_id}"]`);
        if (existingCard) {
            updateExchangeStatus(proposal.proposal_id, proposal.status || existingCard.dataset.status || 'pending');
            return existingCard;
        }
        const emptyState = list.querySelector('.exchanges-empty');
        if (emptyState) emptyState.remove();
        
        const card = document.createElement('div');
        card.className = `exchange-card exchange-${proposal.status || 'pending'}`;
        card.dataset.proposalId = proposal.proposal_id;
        card.dataset.status = proposal.status || 'pending';
        card.onclick = function() { openChat(this); };
        
        // Определяем кто текущий пользователь
        const userData = document.getElementById('userWsData');
        const currentUserId = userData ? parseInt(userData.dataset.userId) : null;
        card.dataset.notificationCount = 0;
        
        // proposal.sender_id и proposal.receiver_id должны приходить с бэкенда
        const isCurrentUserSender = currentUserId && proposal.sender_id === currentUserId;
        
        // Партнёр = НЕ текущий пользователь
        const partnerName = isCurrentUserSender 
            ? (proposal.receiver_name || proposal.sender_name)  // fallback
            : (proposal.sender_name || 'Пользователь');
        const partnerAvatar = isCurrentUserSender
            ? (proposal.receiver_avatar_url || '/static/img/default-avatar.jpg')
            : (proposal.sender_avatar_url || '/static/img/default-avatar.jpg');
        const directionText = isCurrentUserSender ? 'Ваше предложение' : 'Предложенный вам';
        
        // Кнопки действий: isCurrentUserSender = я отправитель, !isCurrentUserSender = я получатель
        let actionsHtml = '';
        const status = proposal.status || 'pending';
        
        if (status === 'pending') {
            if (!isCurrentUserSender) {  // Я получатель — могу принять/отклонить
                actionsHtml = `
                    <button class="btn btn-success btn-sm action-btn" onclick="event.stopPropagation(); acceptProposal(${proposal.proposal_id})">
                        <i class="bi bi-check-lg"></i> Принять
                    </button>
                    <button class="btn btn-danger btn-sm action-btn" onclick="event.stopPropagation(); rejectProposal(${proposal.proposal_id})">
                        <i class="bi bi-x-lg"></i> Отклонить
                    </button>`;
            } else {  // Я отправитель — жду или отменяю
                actionsHtml = `
                    <span class="badge bg-warning text-dark">Ожидает ответа</span>
                    <button class="btn btn-outline-danger btn-sm action-btn" onclick="event.stopPropagation(); rejectProposal(${proposal.proposal_id})">
                        Отменить предложение
                    </button>`;
            }
        } else if (status === 'accepted') {
            if (!isCurrentUserSender) {  // Я получатель — могу завершить
                actionsHtml = `
                    <button class="btn btn-primary btn-sm action-btn" onclick="event.stopPropagation(); completeExchange(${proposal.proposal_id})">
                        <i class="bi bi-check-circle"></i> Завершить обмен
                    </button>`;
            } else {  // Я отправитель — жду
                actionsHtml = `<span class="badge bg-info">Принято, ожидает получения</span>`;
            }
        } else if (status === 'completed') {
            actionsHtml = `<span class="badge bg-success"><i class="bi bi-check"></i> Обмен завершён</span>`;
        } else if (status === 'rejected') {
            actionsHtml = `<span class="badge bg-secondary">Отклонено</span>`;
        }
        
        card.innerHTML = `
            <div class="exchange-card-header">
                <div class="partner-avatar">
                    <img src="${partnerAvatar}" alt="Avatar">
                    <div class="partner-info">
                        <span class="partner-name">${partnerName}</span>
                        <span class="proposal-direction">${directionText}</span>
                    </div>
                </div>
                <span class="exchange-status-badge status-${status}">
                    ${proposal.status_display || 'Ожидает'}
                </span>
            </div>
            <div class="exchange-books">
                ${proposal.requested_book_title ? `
                <div class="book-item">
                    <span class="book-label">Получаете:</span>
                    <span class="book-title">${proposal.requested_book_title}</span>
                </div>` : ''}
                ${proposal.offered_book_title ? `
                <div class="book-item">
                    <span class="book-label">Отдаёте:</span>
                    <span class="book-title">${proposal.offered_book_title}</span>
                </div>` : ''}
            </div>
            <div class="exchange-actions" onclick="event.stopPropagation();">
                ${actionsHtml}
            </div>
            <div class="exchange-meta">
                <span class="exchange-date">${new Date(proposal.updated_at || Date.now()).toLocaleDateString('ru-RU')}</span>
            </div>
        `;
        
        list.insertBefore(card, list.firstChild);
    }
    // Обновление статуса существующего обмена
function updateExchangeStatus(proposalId, status) {
    const card = document.querySelector(`.exchange-card[data-proposal-id="${proposalId}"]`);
    if (!card) {
        
        return;
    }
        
    
    // Обновляем классы статуса
    card.classList.remove('exchange-pending', 'exchange-accepted', 'exchange-rejected', 'exchange-completed');
    card.classList.add(`exchange-${status}`);
    card.dataset.status = status;
    
    // Обновляем бейдж
    const badge = card.querySelector('.exchange-status-badge');
    if (badge) {
        const statusText = {
            'pending': 'Ожидает',
            'accepted': 'Принят',
            'rejected': 'Отклонён',
            'completed': 'Завершён'
        }[status] || status;
        badge.textContent = statusText;
        badge.className = `exchange-status-badge status-${status}`;
        
    } else {
        
    }
    
    // Обновляем кнопки
    const actionsContainer = card.querySelector('.exchange-actions');
    const directionEl = card.querySelector('.proposal-direction');
    

    
    // Надёжный способ определить роль: по текущим кнопкам или по data-атрибуту
    // Если карточка создана через addExchangeCard — direction есть
    // Если из шаблона — тоже есть, но проверим
    
    let isIncoming = false;
    
    if (directionEl) {
        isIncoming = directionEl.textContent.trim() === 'Предложенный вам';
    } else {
        // Fallback: если нет direction — смотрим на текущие кнопки
        const hasAcceptBtn = actionsContainer ? actionsContainer.querySelector('.btn-success') !== null : false;
        isIncoming = hasAcceptBtn;
        
    }
    
    
    
    if (actionsContainer) {
        let newActions = '';
        
        if (status === 'pending') {
            if (isIncoming) {
                newActions = `
                    <button class="btn btn-success btn-sm action-btn" onclick="event.stopPropagation(); acceptProposal(${proposalId})">
                        <i class="bi bi-check-lg"></i> Принять
                    </button>
                    <button class="btn btn-danger btn-sm action-btn" onclick="event.stopPropagation(); rejectProposal(${proposalId})">
                        <i class="bi bi-x-lg"></i> Отклонить
                    </button>`;
            } else {
                newActions = `
                    <span class="badge bg-warning text-dark">Ожидает ответа</span>
                    <button class="btn btn-outline-danger btn-sm action-btn" onclick="event.stopPropagation(); rejectProposal(${proposalId})">
                        Отменить предложение
                    </button>`;
            }
        } else if (status === 'accepted') {
            if (isIncoming) {
                newActions = `
                    <button class="btn btn-primary btn-sm action-btn" onclick="event.stopPropagation(); completeExchange(${proposalId})">
                        <i class="bi bi-check-circle"></i> Завершить обмен
                    </button>`;
            } else {
                newActions = `<span class="badge bg-info">Принято, ожидает получения</span>`;
            }
        } else if (status === 'completed') {
            newActions = `<span class="badge bg-success"><i class="bi bi-check"></i> Обмен завершён</span>`;
        } else if (status === 'rejected') {
            newActions = `<span class="badge bg-secondary">Отклонено</span>`;
        }
        
        actionsContainer.innerHTML = newActions;        
    } 
}
    window.acceptProposal = function(proposalId) {
        fetch(`/proposal/${proposalId}/accept/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCookie('csrftoken'),
                'X-Requested-With': 'XMLHttpRequest'
            }
        })
        .then(r => {
            if (r.ok) {
                // Обновляем UI сразу (оптимистично) или ждём WebSocket
                updateExchangeStatus(proposalId, 'accepted');
            } else {
                alert('Ошибка при принятии обмена');
            }
        })
        .catch(err => console.error('acceptProposal error:', err));
    };

    window.rejectProposal = function(proposalId) {
        fetch(`/proposal/${proposalId}/reject/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCookie('csrftoken'),
                'X-Requested-With': 'XMLHttpRequest'
            }
        })
        .then(r => {
            if (r.ok) {
                updateExchangeStatus(proposalId, 'rejected');
                // Или убрать карточку из списка:
                // const card = document.querySelector(`.exchange-card[data-proposal-id="${proposalId}"]`);
                // if (card) card.remove();
            } else {
                alert('Ошибка при отклонении обмена');
            }
        })
        .catch(err => console.error('rejectProposal error:', err));
    };

    window.completeExchange = function(proposalId) {
        fetch(`/proposal/${proposalId}/complete/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCookie('csrftoken'),
                'X-Requested-With': 'XMLHttpRequest'
            }
        })
        .then(r => {
            if (r.ok) {
                updateExchangeStatus(proposalId, 'completed');
            } else {
                alert('Ошибка при завершении обмена');
            }
        })
        .catch(err => console.error('completeExchange error:', err));
    };

    // Обновление счётчика бейджа
    function updatePendingBadge() {
        updateNotificationBadge();
    }

    // Toast уведомление
    function showToast(title, message) {
        const container = document.getElementById('toastContainer');
        const toast = document.createElement('div');
        toast.className = 'toast align-items-center text-white bg-primary border-0';
        toast.setAttribute('role', 'alert');
        toast.setAttribute('aria-live', 'assertive');
        toast.setAttribute('aria-atomic', 'true');
        
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body">
                    <strong>${title}</strong><br>
                    ${message}
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
            </div>
        `;
        
        container.appendChild(toast);
        const bsToast = new bootstrap.Toast(toast, { autohide: true, delay: 5000 });
        bsToast.show();
    }

    // Открытие модалки обменов
    function openExchangesModal() {
        const modalEl = document.getElementById('exchangesModal');
        const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
        modal.show();
    }

    // Инициализация при загрузке страницы
    
    connectUserWebSocket();
    updateNotificationBadge(); // Инициализация счётчика
    
}

document.addEventListener('DOMContentLoaded', excute_chat);
document.addEventListener('DOMContentLoaded', execute_exchange);
document.addEventListener('DOMContentLoaded', execute);
