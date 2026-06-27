function createParticles() {
    const container = document.getElementById('particles');
    if (!container) return;
    const particleCount = 30;
    for (let i = 0; i < particleCount; i++) {
        const particle = document.createElement('div');
        particle.className = 'particle';
        particle.style.left = Math.random() * 100 + '%';
        particle.style.animationDelay = Math.random() * 15 + 's';
        container.appendChild(particle);
    }
}

document.addEventListener('DOMContentLoaded', () => {
    createParticles();
    const cover = document.querySelector('.book-cover');
    if (cover) {
        cover.addEventListener('mousemove', (e) => {
            const rect = cover.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            const rotateX = (y - rect.height / 2) / 20;
            const rotateY = (rect.width / 2 - x) / 20;
            cover.style.transform = `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg)`;
        });
        cover.addEventListener('mouseleave', () => {
            cover.style.transform = 'perspective(1000px) rotateX(0) rotateY(0)';
        });
    }
});