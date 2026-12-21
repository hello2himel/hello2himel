// Theme handling functions
const getPreferredTheme = () => {
  const savedTheme = localStorage.getItem('theme');
  if (savedTheme) {
    return savedTheme;
  }
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
};

const applyTheme = (theme) => {
  document.documentElement.setAttribute('data-theme', theme);
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute('content', theme === 'dark' ? '#0a0a0a' : '#f5f5f5');
  // Update all theme icons
  const themeIcons = document.querySelectorAll('.theme-toggle i');
  themeIcons.forEach(icon => {
    icon.className = theme === 'dark' ? 'ri-lg ri-sun-fill' : 'ri-lg ri-moon-clear-fill';
  });
  // Name any theme stars after the mode they show
  document.querySelectorAll('.theme-toggle[data-label]').forEach((btn) => {
    const name = theme === 'dark' ? 'Dark mode' : 'Light mode';
    btn.setAttribute('data-label', name);
    btn.setAttribute('aria-label', `Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`);
  });
};

const toggleTheme = () => {
  const currentTheme = document.documentElement.getAttribute('data-theme');
  const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
  localStorage.setItem('theme', newTheme);
  applyTheme(newTheme);
};

// Scroll reveal: one subtle rise per section. Hidden state is JS-gated
// (CSS scopes it under .js), so no-JS and crawlers see everything.
function initReveals() {
  const sections = document.querySelectorAll('main .section');
  if (!sections.length) return;
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduce || !('IntersectionObserver' in window)) {
    sections.forEach((s) => s.classList.add('is-visible'));
    return;
  }
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add('is-visible');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.12, rootMargin: '0px 0px -8% 0px' });
  const revealIfVisible = () => {
    sections.forEach((s) => {
      if (s.classList.contains('is-visible')) return;
      const r = s.getBoundingClientRect();
      if (r.top < window.innerHeight * 0.92 && r.bottom > 0) {
        s.classList.add('is-visible');
        observer.unobserve(s);
      }
    });
  };
  sections.forEach((s) => {
    s.classList.add('reveal');
    observer.observe(s);
  });
  revealIfVisible();
  window.addEventListener('scroll', revealIfVisible, { passive: true });
  window.addEventListener('resize', revealIfVisible);
  // Keyboard users tabbing into a not-yet-visible section reveal it.
  document.addEventListener('focusin', (e) => {
    const section = e.target.closest && e.target.closest('main .section.reveal');
    if (section && !section.classList.contains('is-visible')) {
      section.classList.add('is-visible');
      observer.unobserve(section);
    }
  });
}

// Static starfield: faint fixed dots, no twinkle, no parallax.
function createStars() {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const container = document.getElementById('space-container');
  if (!container || container.childElementCount) return;
  const sizes = ['tiny', 'tiny', 'small', 'small', 'medium', 'bright'];
  const count = Math.min(110, Math.floor((window.innerWidth * window.innerHeight) / 14000));
  for (let i = 0; i < count; i++) {
    const star = document.createElement('div');
    star.className = 'star ' + sizes[Math.floor(Math.random() * sizes.length)];
    star.style.left = (Math.random() * 100).toFixed(2) + '%';
    star.style.top = (Math.random() * 100).toFixed(2) + '%';
    container.appendChild(star);
  }
}

// Moon-phase favicon: draws tonight's actual moon on a canvas and
// installs it as the tab icon. Static /res/favicon.svg remains the fallback.
function setMoonFavicon() {
  try {
    const SYNODIC = 29.530588853;
    const KNOWN_NEW_MOON = Date.UTC(2000, 0, 6, 18, 14) / 86400000;
    const days = Date.now() / 86400000 - KNOWN_NEW_MOON;
    let phase = (days % SYNODIC) / SYNODIC;
    if (phase < 0) phase += 1;

    const S = 64, R = 26, cx = S / 2, cy = S / 2;
    const canvas = document.createElement('canvas');
    canvas.width = S;
    canvas.height = S;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const LIT = '#ededed';
    const DARK = '#4a4a4a';

    // Dark-side base disk (always visible, so new moon still reads).
    ctx.beginPath();
    ctx.arc(cx, cy, R, 0, Math.PI * 2);
    ctx.fillStyle = DARK;
    ctx.fill();

    // Lit region: lit-side semicircle, then the terminator ellipse
    // painted lit (gibbous) or dark (crescent) over it.
    const litLeft = phase > 0.5; // waxing: right lit; waning: left lit
    const gibbous = phase > 0.25 && phase < 0.75;
    const rx = Math.abs(R * Math.cos(2 * Math.PI * phase));
    ctx.fillStyle = LIT;
    ctx.beginPath();
    ctx.arc(cx, cy, R, litLeft ? Math.PI / 2 : -Math.PI / 2, litLeft ? Math.PI * 1.5 : Math.PI / 2);
    ctx.closePath();
    ctx.fill();
    if (rx > 0.5) {
      ctx.fillStyle = gibbous ? LIT : DARK;
      ctx.beginPath();
      ctx.ellipse(cx, cy, rx, R, 0, 0, Math.PI * 2);
      ctx.fill();
    }

    let link = document.querySelector('link[rel="icon"]');
    if (!link) {
      link = document.createElement('link');
      link.rel = 'icon';
      document.head.appendChild(link);
    }
    link.type = 'image/png';
    link.href = canvas.toDataURL('image/png');
  } catch (e) { /* keep static fallback icon */ }
}

// Initialize on DOM content loaded
document.addEventListener('DOMContentLoaded', function () {
  document.documentElement.classList.add('js');
  applyTheme(getPreferredTheme());

  // Load portfolio data (no-op on pages without portfolio sections)
  if (document.querySelector('[data-portfolio-rendered]')) {
    initReveals();
  } else if (typeof loadPortfolioData === 'function') {
    loadPortfolioData();
  }

  // Static stars (skipped under reduced motion)
  createStars();

  // Tonight's moon as the tab icon
  setMoonFavicon();

  // Theme toggle event listeners (constellation star + mobile shortcut)
  const themeToggleButtons = document.querySelectorAll('.theme-toggle');
  themeToggleButtons.forEach(button => {
    if (button) {
      button.addEventListener('click', toggleTheme);
    }
  });

  // Listen for system theme changes
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', e => {
    if (!localStorage.getItem('theme')) {
      applyTheme(e.matches ? 'dark' : 'light');
    }
  });

  // Back-to-top: appears after scrolling past the hero
  const toTop = document.getElementById('to-top');
  if (toTop) {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const syncTop = () => {
      const show = window.scrollY > window.innerHeight * 0.6;
      toTop.classList.toggle('show', show);
      if (show) toTop.removeAttribute('hidden');
      else toTop.setAttribute('hidden', '');
    };
    window.addEventListener('scroll', syncTop, { passive: true });
    syncTop();
    toTop.addEventListener('click', () => {
      window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
    });
  }

  // Dot constellation: highlight the section in view
  const dots = Array.from(document.querySelectorAll('.dotnav a'));
  if (dots.length) {
    const byId = new Map(dots.map(d => [d.getAttribute('href').slice(1), d]));
    const sectionObserver = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        dots.forEach((d) => {
          d.classList.remove('active');
          d.removeAttribute('aria-current');
        });
        const dot = byId.get(entry.target.id);
        if (dot) {
          dot.classList.add('active');
          dot.setAttribute('aria-current', 'true');
        }
      });
    }, { rootMargin: '-45% 0px -45% 0px' });
    document.querySelectorAll('main .section[id], #top').forEach((s) => sectionObserver.observe(s));
  }
});
