document.querySelectorAll('[data-ssl-check-source]').forEach(link => {
    link.addEventListener('click', () => {
        if (typeof window.gtag === 'function') {
            window.gtag('event', 'ssl_check_open', { from: link.dataset.sslCheckSource });
        }
    });
});
