(() => {
    const root = document.documentElement;
    const storageKey = 'kineticlinks-site-theme';
    root.dataset.siteTheme = 'dark';
    try {
        if (localStorage.getItem(storageKey) === 'light') root.dataset.siteTheme = 'light';
    } catch {
        // The default dark appearance is available without storage.
    }

    function setupProductDeck(deck, reduceMotion) {
        const viewport = deck.querySelector('[data-product-viewport]');
        const slides = [...deck.querySelectorAll('[data-product-slide]')];
        const markers = [...deck.querySelectorAll('[data-product-page]')];
        const previous = deck.querySelector('[data-product-prev]');
        const next = deck.querySelector('[data-product-next]');
        const count = deck.querySelector('[data-product-count]');
        const status = deck.querySelector('[data-product-status]');
        let current = -1;
        let touchStart;

        function showPage(index, updateHash = true) {
            if (index < 0 || index >= slides.length || index === current) return;
            const direction = index < current ? -1 : 1;
            const moveFocus = slides[current]?.contains(document.activeElement);
            const animate = current >= 0 && !reduceMotion.matches;
            for (const [position, slide] of slides.entries()) {
                slide.hidden = position !== index;
                if (position === index) markers[position].setAttribute('aria-current', 'page');
                else markers[position].removeAttribute('aria-current');
            }
            const slide = slides[index];
            current = index;
            previous.setAttribute('aria-disabled', String(index === 0));
            next.setAttribute('aria-disabled', String(index === slides.length - 1));
            count.textContent = `${index + 1} / ${slides.length}`;
            status.textContent = `${count.textContent} · ${slide.querySelector('h2').textContent}`;
            if (updateHash) history.replaceState(history.state, '', index === 0
                ? location.pathname + location.search : '#' + slide.id);
            if (moveFocus) markers[index].focus({ preventScroll: true });
            if (animate) {
                slide.getAnimations().forEach(animation => animation.cancel());
                slide.animate([
                    { opacity: 0.65, transform: `translateX(${direction * 16}px)` },
                    { opacity: 1, transform: 'translateX(0)' },
                ], { duration: 190, easing: 'ease-out' });
            }
        }

        function pageFromHash() {
            const fragment = location.hash.slice(1);
            const match = slides.findIndex(slide => slide.id === fragment || slide.dataset.productAlias === fragment);
            if (match >= 0 || !location.hash) showPage(Math.max(0, match), false);
        }

        deck.dataset.ready = '';
        pageFromHash();
        if (current < 0) showPage(0, false);
        deck.querySelector('[data-product-pagination]').hidden = false;
        window.addEventListener('hashchange', pageFromHash);
        previous.addEventListener('click', () => showPage(current - 1));
        next.addEventListener('click', () => showPage(current + 1));
        markers.forEach((marker, index) => marker.addEventListener('click', () => showPage(index)));
        deck.addEventListener('keydown', event => {
            if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
            if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
                event.preventDefault();
                showPage(current + (event.key === 'ArrowLeft' ? -1 : 1));
            }
        });
        viewport.addEventListener('pointerdown', event => {
            if (event.pointerType === 'touch' && event.isPrimary) {
                touchStart = { id: event.pointerId, x: event.clientX, y: event.clientY };
            }
        });
        viewport.addEventListener('pointercancel', () => { touchStart = undefined; });
        viewport.addEventListener('pointerup', event => {
            if (touchStart?.id !== event.pointerId) return;
            const x = event.clientX - touchStart.x;
            const y = event.clientY - touchStart.y;
            touchStart = undefined;
            if (Math.abs(x) >= 50 && Math.abs(x) > Math.abs(y) * 1.4) showPage(current + (x < 0 ? 1 : -1));
        });
    }

    document.addEventListener('DOMContentLoaded', () => {
        const themeToggle = document.querySelector('[data-site-theme-toggle]');
        const updateThemeButton = () => {
            const light = root.dataset.siteTheme === 'light';
            themeToggle.textContent = light ? themeToggle.dataset.themeDark : themeToggle.dataset.themeLight;
        };
        themeToggle.hidden = false;
        updateThemeButton();
        themeToggle.addEventListener('click', () => {
            const theme = root.dataset.siteTheme === 'light' ? 'dark' : 'light';
            root.dataset.siteTheme = theme;
            updateThemeButton();
            try {
                localStorage.setItem(storageKey, theme);
            } catch {
                // The theme still applies to this page when storage is unavailable.
            }
        });

        const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
        const deck = document.querySelector('[data-product-deck]');
        if (deck) setupProductDeck(deck, reduceMotion);

        const flow = document.querySelector('[data-ssl-flow]');
        if (!flow) return;
        const play = flow.querySelector('[data-flow-play]');
        const resumeLabel = play.getAttribute('aria-label');
        const pauseLabel = play.dataset.flowPause || '暫停播放';
        const status = flow.querySelector('[data-flow-status]');
        const stepList = flow.querySelector('[data-flow-steps]');
        const steps = [...stepList.querySelectorAll('button')];
        const results = [...flow.querySelectorAll('[data-flow-result]')];
        let playing = !reduceMotion.matches;
        let stepIndex = 0;
        let inView = false;
        let timer;

        function showStep(index) {
            stepIndex = index;
            for (const [position, step] of steps.entries()) {
                if (position === index) step.setAttribute('aria-current', 'step');
                else step.removeAttribute('aria-current');
                results[position].hidden = position !== index;
            }
            if (!reduceMotion.matches) {
                results[index].animate([
                    { opacity: 0.55, transform: 'translateY(4px)' },
                    { opacity: 1, transform: 'translateY(0)' },
                ], { duration: 180, easing: 'ease-out' });
            }
        }

        function schedule() {
            clearTimeout(timer);
            if (!playing || document.hidden || !inView) return;
            timer = setTimeout(() => {
                showStep((stepIndex + 1) % steps.length);
                schedule();
            }, 3200);
        }

        function updatePlayback(value) {
            playing = value;
            play.toggleAttribute('data-playing', playing);
            play.setAttribute('aria-label', playing ? pauseLabel : resumeLabel);
            schedule();
        }

        stepList.hidden = false;
        play.hidden = false;
        updatePlayback(playing);
        new IntersectionObserver(([entry]) => {
            inView = entry.isIntersecting;
            schedule();
        }).observe(flow);
        document.addEventListener('visibilitychange', schedule);
        reduceMotion.addEventListener('change', event => {
            if (event.matches) updatePlayback(false);
        });
        play.addEventListener('click', () => {
            status.textContent = '';
            updatePlayback(!playing);
        });
        for (const [index, step] of steps.entries()) {
            step.addEventListener('click', () => {
                updatePlayback(false);
                showStep(index);
                status.textContent = results[index].querySelector('h3').textContent;
            });
        }
    });
})();
