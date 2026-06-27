document.addEventListener('DOMContentLoaded', () => {
    const mapElement = document.getElementById('bookTraderMap');
    if (!mapElement || !window.L) return;

    const map = L.map(mapElement).setView([42.8746, 74.5698], 12);

    L.tileLayer('https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png', {
        maxZoom: 20,
        subdomains: 'abcd',
        attribution: '&copy; OpenStreetMap contributors &copy; CARTO'
    }).addTo(map);

    const userLayer = L.layerGroup().addTo(map);
    const searchLayer = L.layerGroup().addTo(map);

    let originPoint = getInitialOrigin();

    const userStyle = {
        radius: 8,
        fillColor: '#2563eb',
        color: '#1d4ed8',
        weight: 2,
        opacity: 1,
        fillOpacity: 0.78
    };

    const searchUserStyle = {
        ...userStyle,
        fillColor: '#0ea5e9',
        color: '#0284c7',
        radius: 9
    };

    const radiusInput = document.getElementById('radiusInput');
    const latInput = document.getElementById('latInput');
    const lngInput = document.getElementById('lngInput');
    const searchForm = document.getElementById('mapSearchForm');
    const resetBtn = document.getElementById('mapResetBtn');
    const searchStatus = document.getElementById('mapSearchStatus');

    if (originPoint) {
        setOriginInputs(originPoint.lat, originPoint.lng);
    }

    function getCookie(name) {
        const value = `; ${document.cookie}`;
        const parts = value.split(`; ${name}=`);
        return parts.length === 2 ? parts.pop().split(';').shift() : '';
    }

    function getInitialOrigin() {
        const lat = Number(mapElement.dataset.currentLat);
        const lng = Number(mapElement.dataset.currentLng);
        if (Number.isFinite(lat) && Number.isFinite(lng)) {
            return { lat, lng };
        }
        return null;
    }

    function setOriginInputs(lat, lng) {
        if (latInput) latInput.value = lat.toFixed(6);
        if (lngInput) lngInput.value = lng.toFixed(6);
    }

    function escapeHtml(value) {
        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    }

    function formatDistance(distance) {
        if (!Number.isFinite(distance)) return '';
        if (distance < 1) {
            return `${Math.round(distance * 1000)} м`;
        }
        return `${distance.toFixed(distance < 10 ? 2 : 1)} км`;
    }

    function distanceKm(first, second) {
        const earthRadiusKm = 6371;
        const dLat = toRadians(second.lat - first.lat);
        const dLng = toRadians(second.lng - first.lng);
        const lat1 = toRadians(first.lat);
        const lat2 = toRadians(second.lat);
        const a = Math.sin(dLat / 2) ** 2
            + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLng / 2) ** 2;
        return earthRadiusKm * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }

    function toRadians(value) {
        return value * Math.PI / 180;
    }

    function getPointDistance(point, item) {
        if (Number.isFinite(item.distance)) return item.distance;
        if (!point) return null;
        return distanceKm(point, { lat: Number(item.lat), lng: Number(item.lng) });
    }

    function userPopup(user, distance) {
        const username = escapeHtml(user.username || `Пользователь #${user.id}`);
        const distanceLine = Number.isFinite(distance)
            ? `<div class="bt-map-popup-meta">Расстояние: ${formatDistance(distance)}</div>`
            : '';

        return `
            <div class="bt-map-popup">
                <div class="bt-map-popup-title">${username}</div>
                <div class="bt-map-popup-meta">Пользователь</div>
                ${distanceLine}
                <a class="bt-map-popup-link" href="/profile/${encodeURIComponent(user.id)}/">Профиль</a>
            </div>
        `;
    }

    function drawPoints(data, options = {}) {
        const pointForDistance = options.origin || originPoint;
        const userMarkerStyle = options.search ? searchUserStyle : userStyle;
        const bounds = [];

        userLayer.clearLayers();

        (data.users || []).forEach(user => {
            const point = [Number(user.lat), Number(user.lng)];
            const distance = getPointDistance(pointForDistance, user);
            bounds.push(point);
            const marker = L.circleMarker(point, userMarkerStyle)
                .bindPopup(userPopup(user, distance))
                .addTo(userLayer);
            marker.bringToFront();
        });

        if (bounds.length) {
            map.fitBounds(bounds, { padding: [32, 32], maxZoom: options.search ? 15 : 14 });
        }
    }

    function drawSearchArea(lat, lng, radius) {
        searchLayer.clearLayers();
        L.circle([lat, lng], {
            radius: radius * 1000,
            color: '#7c3aed',
            weight: 2,
            opacity: 0.85,
            fillColor: '#7c3aed',
            fillOpacity: 0.08,
            interactive: false
        }).addTo(searchLayer);
        L.circleMarker([lat, lng], {
            radius: 6,
            fillColor: '#7c3aed',
            color: '#ffffff',
            weight: 2,
            opacity: 1,
            fillOpacity: 1
        }).bindPopup('Центр поиска').addTo(searchLayer);
        userLayer.eachLayer(layer => layer.bringToFront());
    }

    async function loadPoints() {
        const response = await fetch('/api/map/points/');
        if (!response.ok) return;

        const data = await response.json();
        drawPoints(data);
        if (searchStatus) {
            searchStatus.textContent = `Показано пользователей: ${data.users.length}.`;
        }
    }

    async function searchNearby(lat, lng, radius) {
        const params = new URLSearchParams({
            lat: String(lat),
            lng: String(lng),
            radius: String(radius)
        });
        const response = await fetch(`/api/search/nearby/?${params.toString()}`);
        if (!response.ok) {
            throw new Error('Не удалось выполнить поиск');
        }
        return response.json();
    }

    function readSearchValues() {
        const radius = Number(radiusInput?.value);
        let lat = Number(latInput?.value);
        let lng = Number(lngInput?.value);

        if (!Number.isFinite(lat) || !Number.isFinite(lng)) {
            const center = map.getCenter();
            lat = center.lat;
            lng = center.lng;
            setOriginInputs(lat, lng);
        }

        if (!Number.isFinite(radius) || radius <= 0) {
            throw new Error('Укажите радиус больше 0');
        }
        if (lat < -90 || lat > 90 || lng < -180 || lng > 180) {
            throw new Error('Координаты вне допустимого диапазона');
        }

        return { lat, lng, radius };
    }

    async function updateLocation(lat, lng) {
        const response = await fetch('/api/location/update/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({ lat, lng })
        });

        if (!response.ok) {
            throw new Error('Failed to update location');
        }
        return response.json();
    }

    const updateLocationBtn = document.getElementById('updateLocationBtn');
    if (updateLocationBtn && navigator.geolocation) {
        updateLocationBtn.addEventListener('click', () => {
            updateLocationBtn.disabled = true;
            updateLocationBtn.textContent = 'Обновляем...';

            navigator.geolocation.getCurrentPosition(
                async position => {
                    try {
                        const lat = position.coords.latitude;
                        const lng = position.coords.longitude;
                        await updateLocation(lat, lng);
                        originPoint = { lat, lng };
                        setOriginInputs(lat, lng);
                        await loadPoints();
                        updateLocationBtn.textContent = 'Геолокация обновлена';
                    } catch (error) {
                        console.error(error);
                        updateLocationBtn.textContent = 'Не удалось обновить';
                    } finally {
                        setTimeout(() => {
                            updateLocationBtn.disabled = false;
                            updateLocationBtn.textContent = 'Обновить мою геолокацию';
                        }, 1400);
                    }
                },
                () => {
                    updateLocationBtn.disabled = false;
                    updateLocationBtn.textContent = 'Нет доступа к GPS';
                    setTimeout(() => {
                        updateLocationBtn.textContent = 'Обновить мою геолокацию';
                    }, 1800);
                },
                { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
            );
        });
    }

    if (searchForm) {
        searchForm.addEventListener('submit', async event => {
            event.preventDefault();

            try {
                const { lat, lng, radius } = readSearchValues();
                originPoint = { lat, lng };
                const data = await searchNearby(lat, lng, radius);
                drawPoints(data, { origin: originPoint, search: true });
                drawSearchArea(lat, lng, radius);
                if (searchStatus) {
                    searchStatus.textContent = `Найдено пользователей в радиусе ${formatDistance(radius)}: ${data.users.length}.`;
                }
            } catch (error) {
                console.error(error);
                if (searchStatus) {
                    searchStatus.textContent = error.message;
                }
            }
        });
    }

    if (resetBtn) {
        resetBtn.addEventListener('click', async () => {
            searchLayer.clearLayers();
            await loadPoints();
        });
    }

    map.on('moveend', () => {
        if (!latInput?.value || !lngInput?.value) {
            const center = map.getCenter();
            setOriginInputs(center.lat, center.lng);
        }
    });

    loadPoints();
});
