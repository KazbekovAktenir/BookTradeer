/**
 * BookTrader Reader Module
 * Modern book reader with pagination, font controls, and progress tracking
 */

(function() {
    'use strict';

    // ============================================
    // Configuration & State
    // ============================================
    const CONFIG = {
        minFontSize: 12,
        maxFontSize: 32,
        fontSizeStep: 2,
        defaultFontSize: 18,
        defaultLineHeight: 1.8,
        storagePrefix: 'bookreader_',
        hintShowDuration: 3000,
    };

    const state = {
        bookId: null,
        currentPage: 1,
        totalPages: 1,
        fontSize: CONFIG.defaultFontSize,
        lineHeight: CONFIG.defaultLineHeight,
        viewMode: 'paginated', // 'paginated' | 'scrolled'
        isSettingsOpen: false,
        contentHeight: 0,
        viewportHeight: 0,
        charsPerPage: 0,
        pages: [],
        touchStartX: 0,
        touchStartY: 0,
        savedPosition: 0,
        readerMode: 'text',
        bookFileUrl: '',
        epubBook: null,
        epubRendition: null,
    };

    // ============================================
    // DOM Elements Cache
    // ============================================
    const elements = {};

    function cacheElements() {
        const container = document.getElementById('reader');
        if (!container) return false;

        state.bookId = container.dataset.bookId;
        state.readerMode = container.dataset.readerMode || 'text';
        state.bookFileUrl = container.dataset.bookFileUrl || '';

        elements.container = container;
        elements.viewport = document.getElementById('readerViewport');
        elements.content = document.getElementById('readerContent');
        elements.progressBar = document.getElementById('progressBar');
        elements.progressText = document.getElementById('progressText');
        elements.prevBtn = document.getElementById('prevBtn');
        elements.nextBtn = document.getElementById('nextBtn');
        elements.currentPageEl = document.getElementById('currentPage');
        elements.totalPagesEl = document.getElementById('totalPages');
        elements.settingsBtn = document.getElementById('settingsBtn');
        elements.settingsPanel = document.getElementById('settingsPanel');
        elements.settingsOverlay = document.getElementById('settingsOverlay');
        elements.decreaseFont = document.getElementById('decreaseFont');
        elements.increaseFont = document.getElementById('increaseFont');
        elements.fontSizeValue = document.getElementById('fontSizeValue');
        elements.hint = document.getElementById('readerHint');
        elements.viewModeBtns = document.querySelectorAll('.reader-view-btn');
        elements.lineHeightBtns = document.querySelectorAll('.reader-line-btn');

        return true;
    }

    // ============================================
    // Storage Helpers
    // ============================================
    function getStorageKey(key) {
        return `${CONFIG.storagePrefix}${state.bookId}_${key}`;
    }

    function loadSettings() {
        try {
            const savedFont = localStorage.getItem(getStorageKey('fontSize'));
            const savedLineHeight = localStorage.getItem(getStorageKey('lineHeight'));
            const savedMode = localStorage.getItem(getStorageKey('viewMode'));
            const savedPage = localStorage.getItem(getStorageKey('page'));

            if (savedFont) state.fontSize = parseInt(savedFont, 10);
            if (savedLineHeight) state.lineHeight = parseFloat(savedLineHeight);
            if (savedMode && ['paginated', 'scrolled'].includes(savedMode)) {
                state.viewMode = savedMode;
            }
            if (savedPage) state.savedPosition = parseInt(savedPage, 10);
        } catch (e) {
            console.warn('BookReader: Failed to load settings', e);
        }
    }

    function saveSetting(key, value) {
        try {
            localStorage.setItem(getStorageKey(key), String(value));
        } catch (e) {
            console.warn('BookReader: Failed to save setting', e);
        }
    }

    // ============================================
    // Pagination Logic
    // ============================================
    function calculatePages() {
        if (!elements.content || !elements.viewport) return;

        if (state.readerMode !== 'text') {
            updateUI();
            return;
        }

        const viewportHeight = elements.viewport.clientHeight;
        const contentHeight = elements.content.scrollHeight;

        state.viewportHeight = viewportHeight;
        state.contentHeight = contentHeight;

        if (state.viewMode === 'scrolled') {
            state.totalPages = 1;
            state.currentPage = 1;
            updateUI();
            return;
        }

        // Calculate approximate pages based on content height
        // Add padding for safety
        const effectiveViewportHeight = viewportHeight - 64; // Account for padding
        const rawPages = Math.ceil(contentHeight / effectiveViewportHeight);
        
        // More accurate calculation using text nodes
        const paragraphs = elements.content.querySelectorAll('p, h1, h2, h3, h4, blockquote');
        const pages = [];
        let currentPageHeight = 0;
        let currentPageElements = [];
        const pageHeightLimit = effectiveViewportHeight;

        paragraphs.forEach((el) => {
            const elHeight = el.offsetHeight + 
                parseInt(getComputedStyle(el).marginBottom, 10) +
                parseInt(getComputedStyle(el).marginTop, 10);

            if (currentPageHeight + elHeight > pageHeightLimit && currentPageElements.length > 0) {
                pages.push([...currentPageElements]);
                currentPageElements = [el];
                currentPageHeight = elHeight;
            } else {
                currentPageElements.push(el);
                currentPageHeight += elHeight;
            }
        });

        if (currentPageElements.length > 0) {
            pages.push(currentPageElements);
        }

        state.pages = pages;
        state.totalPages = Math.max(pages.length, 1);

        // Restore saved position
        if (state.savedPosition > 0 && state.savedPosition <= state.totalPages) {
            state.currentPage = state.savedPosition;
        } else {
            state.currentPage = 1;
        }

        applyPageTransform();
        updateUI();
    }

    function applyPageTransform() {
        if (state.viewMode === 'scrolled') {
            elements.content.style.transform = 'none';
            return;
        }

        const pageIndex = state.currentPage - 1;
        let offsetY = 0;

        for (let i = 0; i < pageIndex; i++) {
            if (state.pages[i]) {
                state.pages[i].forEach(el => {
                    offsetY += el.offsetHeight + 
                        parseInt(getComputedStyle(el).marginBottom, 10) +
                        parseInt(getComputedStyle(el).marginTop, 10);
                });
            }
        }

        elements.content.style.transform = `translateY(-${offsetY}px)`;
    }

    function goToPage(pageNum) {
        if (pageNum < 1 || pageNum > state.totalPages) return;
        
        const direction = pageNum > state.currentPage ? 'next' : 'prev';
        state.currentPage = pageNum;
        
        // Add transition animation
        elements.content.classList.remove('page-transition-next', 'page-transition-prev');
        void elements.content.offsetWidth; // Trigger reflow
        elements.content.classList.add(`page-transition-${direction}`);

        applyPageTransform();
        updateUI();
        saveSetting('page', state.currentPage);

        // Remove animation class after transition
        setTimeout(() => {
            elements.content.classList.remove('page-transition-next', 'page-transition-prev');
        }, 400);
    }

    function nextPage() {
        if (state.readerMode === 'epub' && state.epubRendition) {
            state.epubRendition.next();
            return;
        }

        if (state.currentPage < state.totalPages) {
            goToPage(state.currentPage + 1);
        }
    }

    function prevPage() {
        if (state.readerMode === 'epub' && state.epubRendition) {
            state.epubRendition.prev();
            return;
        }

        if (state.currentPage > 1) {
            goToPage(state.currentPage - 1);
        }
    }

    // ============================================
    // Progress Calculation
    // ============================================
    function updateProgress() {
        const progress = state.totalPages > 0 
            ? ((state.currentPage / state.totalPages) * 100) 
            : 0;
        
        const roundedProgress = Math.round(progress);
        
        elements.progressBar.style.width = `${progress}%`;
        elements.progressText.textContent = `${roundedProgress}%`;
    }

    // ============================================
    // Font Controls
    // ============================================
    function updateFontSize() {
        document.documentElement.style.setProperty('--reader-font-size', `${state.fontSize}px`);
        elements.fontSizeValue.textContent = `${state.fontSize}px`;
        
        elements.decreaseFont.disabled = state.fontSize <= CONFIG.minFontSize;
        elements.increaseFont.disabled = state.fontSize >= CONFIG.maxFontSize;
        
        saveSetting('fontSize', state.fontSize);

        updateEpubTheme();
        
        // Recalculate pages after font change (debounced)
        clearTimeout(state.resizeTimeout);
        state.resizeTimeout = setTimeout(() => {
            calculatePages();
        }, 300);
    }

    function increaseFont() {
        if (state.fontSize < CONFIG.maxFontSize) {
            state.fontSize += CONFIG.fontSizeStep;
            updateFontSize();
        }
    }

    function decreaseFont() {
        if (state.fontSize > CONFIG.minFontSize) {
            state.fontSize -= CONFIG.fontSizeStep;
            updateFontSize();
        }
    }

    // ============================================
    // Line Height Controls
    // ============================================
    function setLineHeight(height) {
        state.lineHeight = parseFloat(height);
        document.documentElement.style.setProperty('--reader-line-height', height);
        saveSetting('lineHeight', state.lineHeight);

        updateEpubTheme();
        
        elements.lineHeightBtns.forEach(btn => {
            btn.classList.toggle('active', parseFloat(btn.dataset.height) === state.lineHeight);
        });

        clearTimeout(state.resizeTimeout);
        state.resizeTimeout = setTimeout(() => {
            calculatePages();
        }, 300);
    }

    // ============================================
    // View Mode Controls
    // ============================================
    function setViewMode(mode) {
        if (state.readerMode !== 'text') return;

        state.viewMode = mode;
        saveSetting('viewMode', mode);

        elements.viewModeBtns.forEach(btn => {
            btn.classList.toggle('active', btn.dataset.mode === mode);
        });

        if (mode === 'scrolled') {
            elements.viewport.classList.add('scrolled-mode');
            elements.content.style.transform = 'none';
            state.totalPages = 1;
            state.currentPage = 1;
        } else {
            elements.viewport.classList.remove('scrolled-mode');
            calculatePages();
        }

        updateUI();
    }

    // ============================================
    // Settings Panel
    // ============================================
    function toggleSettings() {
        state.isSettingsOpen = !state.isSettingsOpen;
        elements.settingsPanel.classList.toggle('open', state.isSettingsOpen);
        elements.settingsOverlay.classList.toggle('open', state.isSettingsOpen);
        elements.settingsBtn.classList.toggle('active', state.isSettingsOpen);
    }

    function closeSettings() {
        state.isSettingsOpen = false;
        elements.settingsPanel.classList.remove('open');
        elements.settingsOverlay.classList.remove('open');
        elements.settingsBtn.classList.remove('active');
    }

    // ============================================
    // UI Updates
    // ============================================
    function updateUI() {
        elements.currentPageEl.textContent = state.currentPage;
        elements.totalPagesEl.textContent = state.totalPages;
        
        elements.prevBtn.disabled = state.currentPage <= 1;
        elements.nextBtn.disabled = state.currentPage >= state.totalPages;
        
        updateProgress();
    }

    // ============================================
    // Keyboard Navigation
    // ============================================
    function handleKeydown(e) {
        // Ignore if user is typing in an input
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;

        switch(e.key) {
            case 'ArrowRight':
            case 'ArrowDown':
            case ' ':
                e.preventDefault();
                nextPage();
                break;
            case 'ArrowLeft':
            case 'ArrowUp':
                e.preventDefault();
                prevPage();
                break;
            case 'Home':
                e.preventDefault();
                goToPage(1);
                break;
            case 'End':
                e.preventDefault();
                goToPage(state.totalPages);
                break;
            case 'Escape':
                if (state.isSettingsOpen) {
                    closeSettings();
                }
                break;
        }
    }

    // ============================================
    // Touch / Swipe Support
    // ============================================
    function handleTouchStart(e) {
        state.touchStartX = e.touches[0].clientX;
        state.touchStartY = e.touches[0].clientY;
    }

    function handleTouchEnd(e) {
        if (!state.touchStartX || !state.touchStartY) return;

        const touchEndX = e.changedTouches[0].clientX;
        const touchEndY = e.changedTouches[0].clientY;

        const diffX = state.touchStartX - touchEndX;
        const diffY = state.touchStartY - touchEndY;

        // Only handle horizontal swipes
        if (Math.abs(diffX) > Math.abs(diffY) && Math.abs(diffX) > 50) {
            if (diffX > 0) {
                nextPage();
            } else {
                prevPage();
            }
        }

        state.touchStartX = 0;
        state.touchStartY = 0;
    }

    // ============================================
    // Click Navigation (click on sides of content)
    // ============================================
    function handleViewportClick(e) {
        if (state.readerMode !== 'text') return;
        if (state.viewMode === 'scrolled') return;
        if (e.target.closest('.reader-nav-btn')) return;

        const rect = elements.viewport.getBoundingClientRect();
        const clickX = e.clientX - rect.left;
        const width = rect.width;
        const zoneWidth = width * 0.25; // 25% zones on each side

        if (clickX < zoneWidth) {
            prevPage();
        } else if (clickX > width - zoneWidth) {
            nextPage();
        }
    }

    // ============================================
    // Hint Display
    // ============================================
    function showHint() {
        elements.hint.classList.add('show');
        setTimeout(() => {
            elements.hint.classList.remove('show');
        }, CONFIG.hintShowDuration);
    }

    // ============================================
    // Resize Handler
    // ============================================
    function handleResize() {
        if (state.readerMode === 'epub' && state.epubRendition) {
            // Для EPUB resize обрабатывает сама библиотека
            return;
        }

        clearTimeout(state.resizeTimeout);
        state.resizeTimeout = setTimeout(() => {
            calculatePages();
        }, 250);
    }

    // ============================================
    // Scroll Handler (for scrolled mode)
    // ============================================
    function handleScroll() {
        if (state.readerMode !== 'text') return;
        if (state.viewMode !== 'scrolled') return;

        const scrollTop = elements.viewport.scrollTop;
        const scrollHeight = elements.viewport.scrollHeight - elements.viewport.clientHeight;
        const progress = scrollHeight > 0 ? (scrollTop / scrollHeight) * 100 : 0;

        elements.progressBar.style.width = `${progress}%`;
        elements.progressText.textContent = `${Math.round(progress)}%`;
        elements.currentPageEl.textContent = '—';
        elements.totalPagesEl.textContent = '—';
    }

    // ============================================
    // Event Listeners Setup
    // ============================================
    function bindEvents() {
        // Navigation buttons
        elements.prevBtn.addEventListener('click', prevPage);
        elements.nextBtn.addEventListener('click', nextPage);

        // Settings
        elements.settingsBtn.addEventListener('click', toggleSettings);
        elements.settingsOverlay.addEventListener('click', closeSettings);

        // Font controls
        elements.decreaseFont.addEventListener('click', decreaseFont);
        elements.increaseFont.addEventListener('click', increaseFont);

        // View mode (только для text)
        elements.viewModeBtns.forEach(btn => {
            btn.addEventListener('click', () => setViewMode(btn.dataset.mode));
        });

        // Line height
        elements.lineHeightBtns.forEach(btn => {
            btn.addEventListener('click', () => setLineHeight(btn.dataset.height));
        });

        // Keyboard
        document.addEventListener('keydown', handleKeydown);

        // Touch
        elements.viewport.addEventListener('touchstart', handleTouchStart, { passive: true });
        elements.viewport.addEventListener('touchend', handleTouchEnd);

        // Click zones (только для text)
        elements.viewport.addEventListener('click', handleViewportClick);

        // Scroll (для scrolled mode)
        elements.viewport.addEventListener('scroll', handleScroll, { passive: true });

        // Resize — НЕ добавляем здесь для EPUB, управляется в initEpubReader
        if (state.readerMode !== 'epub') {
            window.addEventListener('resize', handleResize);
        }
    }

    // ============================================
    // EPUB Lifecycle
    // ============================================
    function destroyEpubReader() {
        if (state.epubRendition) {
            try {
                state.epubRendition.destroy();
            } catch (e) {
                console.warn('BookReader: Failed to destroy rendition', e);
            }
            state.epubRendition = null;
        }
        if (state.epubBook) {
            try {
                state.epubBook.destroy();
            } catch (e) {
                console.warn('BookReader: Failed to destroy book', e);
            }
            state.epubBook = null;
        }
        const epubMount = document.getElementById('epubReader');
        if (epubMount) {
            epubMount.innerHTML = '';
        }
    }

    function updateEpubTheme() {
        if (!state.epubRendition || !state.epubRendition.themes) return;

        try {
            state.epubRendition.themes.default({
                body: {
                    'font-size': `${state.fontSize}px`,
                    'line-height': String(state.lineHeight),
                    'color': '#333333',
                    'font-family': '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
                    'padding': '20px',
                },
                p: {
                    'line-height': String(state.lineHeight),
                    'text-align': 'justify',
                    'margin-bottom': '1em',
                },
            });
        } catch (e) {
            console.warn('BookReader: Failed to apply theme', e);
        }
    }

    function initPdfReader() {
        state.totalPages = 1;
        state.currentPage = 1;
        updateUI();
        elements.progressBar.style.width = '100%';
        elements.progressText.textContent = '100%';
    }

    function initEpubReader() {
        // 1. Проверка зависимостей
        if (!state.bookFileUrl) {
            elements.content.innerHTML = '<div class="reader-format-error">URL файла EPUB не указан.</div>';
            state.totalPages = 1;
            state.currentPage = 1;
            updateUI();
            return;
        }

        if (typeof window.ePub !== 'function') {
            elements.content.innerHTML = '<div class="reader-format-error">Библиотека epub.js не загружена. Проверьте подключение JSZip и epub.min.js.</div>';
            state.totalPages = 1;
            state.currentPage = 1;
            updateUI();
            return;
        }

        // 2. Очистка предыдущего EPUB
        destroyEpubReader();

        // 3. Переключение видимости контейнеров
        elements.container.classList.add('reader-mode-epub');
        elements.content.style.display = 'none';
        
        const epubMount = document.getElementById('epubReader');
        if (!epubMount) {
            console.error('BookReader: epubReader container not found in DOM');
            elements.content.style.display = '';
            elements.content.innerHTML = '<div class="reader-format-error">Контейнер EPUB-читалки не найден в DOM.</div>';
            state.totalPages = 1;
            state.currentPage = 1;
            updateUI();
            return;
        }

        epubMount.style.display = 'block';
        epubMount.style.width = '100%';
        epubMount.style.height = '100%';
        epubMount.innerHTML = '';

        // 4. ОТКЛЮЧАЕМ resize listener на время инициализации (критично!)
        window.removeEventListener('resize', handleResize);

        // 5. Инициализация через requestAnimationFrame + setTimeout для гарантии layout
        requestAnimationFrame(() => {
            setTimeout(() => {
                try {
                    // ePub() может вернуть Promise — обрабатываем оба случая
                    const bookOrPromise = window.ePub(state.bookFileUrl);

                    const initBook = (book) => {
                        state.epubBook = book;
                        state.totalPages = 100;
                        state.currentPage = 1;

                        state.epubRendition = book.renderTo(epubMount, {
                            width: '100%',
                            height: '100%',
                            flow: 'scrolled-doc',      // вертикальная прокрутка — стабильнее
                            manager: 'default',
                            view: 'iframe',             // явно указываем iframe
                            fullsize: true,
                        });

                        // Восстановление позиции
                        const savedCfi = localStorage.getItem(getStorageKey('epubCfi'));
                        const displayTarget = savedCfi || undefined;

                        state.epubRendition.display(displayTarget)
                            .then(() => {
                                console.log('BookReader: EPUB rendered successfully');
                                updateEpubTheme();

                                // Включаем resize listener обратно ПОСЛЕ рендера
                                window.addEventListener('resize', handleResize);
                            })
                            .catch(error => {
                                console.error('BookReader: EPUB display failed', error);
                                epubMount.innerHTML = '<div class="reader-format-error">Не удалось открыть EPUB. Попробуйте перезагрузить страницу.</div>';
                                window.addEventListener('resize', handleResize);
                            });

                        // Генерация locations для прогресса
                        if (book.locations && typeof book.locations.generate === 'function') {
                            book.ready.then(() => {
                                return book.locations.generate(1000);
                            }).catch(err => {
                                console.warn('BookReader: Locations generation failed', err);
                            });
                        }

                        // Обработчик смены позиции
                        state.epubRendition.on('relocated', location => {
                            let progress = 0;
                            try {
                                if (book.locations && book.locations.length() > 0) {
                                    const pct = book.locations.percentageFromCfi(location.start.cfi);
                                    progress = Math.max(0, Math.min(100, Math.round(pct * 100)));
                                }
                            } catch (err) {
                                console.warn('BookReader: Progress calc failed', err);
                            }

                            state.currentPage = Math.max(1, progress || 1);
                            elements.currentPageEl.textContent = progress;
                            elements.totalPagesEl.textContent = '100';
                            elements.progressBar.style.width = `${progress}%`;
                            elements.progressText.textContent = `${progress}%`;
                            elements.prevBtn.disabled = location.atStart;
                            elements.nextBtn.disabled = location.atEnd;

                            try {
                                saveSetting('epubCfi', location.start.cfi);
                            } catch (err) {
                                console.warn('BookReader: Failed to save CFI', err);
                            }
                        });
                    };

                    // Обработка если ePub() вернул Promise
                    if (bookOrPromise && typeof bookOrPromise.then === 'function') {
                        bookOrPromise.then(initBook).catch(err => {
                            console.error('BookReader: ePub() promise rejected', err);
                            epubMount.innerHTML = '<div class="reader-format-error">Ошибка загрузки EPUB: ' + err.message + '</div>';
                            window.addEventListener('resize', handleResize);
                        });
                    } else {
                        initBook(bookOrPromise);
                    }

                } catch (error) {
                    console.error('BookReader: EPUB initialization failed', error);
                    epubMount.innerHTML = '<div class="reader-format-error">Критическая ошибка: ' + error.message + '</div>';
                    window.addEventListener('resize', handleResize);
                }
            }, 100); // 100ms delay для гарантии layout
        });
    }

    // ============================================
    // Initialization
    // ============================================
    function init() {
        if (!cacheElements()) {
            console.error('BookReader: Required DOM elements not found');
            return;
        }

        loadSettings();

        // Apply loaded settings
        document.documentElement.style.setProperty('--reader-font-size', `${state.fontSize}px`);
        document.documentElement.style.setProperty('--reader-line-height', state.lineHeight);
        elements.fontSizeValue.textContent = `${state.fontSize}px`;

        // Set active states for controls
        elements.viewModeBtns.forEach(btn => {
            btn.classList.toggle('active', btn.dataset.mode === state.viewMode);
        });

        elements.lineHeightBtns.forEach(btn => {
            btn.classList.toggle('active', parseFloat(btn.dataset.height) === state.lineHeight);
        });

        if (state.readerMode === 'pdf') {
            bindEvents();
            initPdfReader();
            return;
        }

        if (state.readerMode === 'epub') {
            // Для EPUB bindEvents без resize listener
            bindEvents();
            // initEpubReader сам управляет resize listener
            initEpubReader();
            return;
        }

        // Text mode
        const initAttempts = [0, 100, 500, 1000];
        initAttempts.forEach(delay => {
            setTimeout(() => {
                if (state.viewMode === 'paginated') {
                    calculatePages();
                } else {
                    setViewMode('scrolled');
                }
                updateFontSize();
            }, delay);
        });

        bindEvents();

        // Show keyboard hint on first visit
        const hintShown = sessionStorage.getItem(`${CONFIG.storagePrefix}hint_shown`);
        if (!hintShown) {
            setTimeout(showHint, 1000);
            sessionStorage.setItem(`${CONFIG.storagePrefix}hint_shown`, 'true');
        }

        console.log('BookReader initialized for book #' + state.bookId);
    }

    // Start when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
