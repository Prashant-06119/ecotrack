/**
 * EcoTrack – main.js
 * Sidebar toggle, user menu dropdown, flash auto-dismiss, Chart.js canvas init
 */

(function () {
  'use strict';

  /* ── Sidebar Toggle ── */
  const sidebar = document.getElementById('sidebar');
  const sidebarToggle = document.getElementById('sidebarToggle');
  const sidebarOverlay = document.getElementById('sidebarOverlay');

  function openSidebar() {
    if (!sidebar) return;
    sidebar.classList.add('open');
    if (sidebarOverlay) sidebarOverlay.classList.add('show');
    document.body.style.overflow = 'hidden';
  }

  function closeSidebar() {
    if (!sidebar) return;
    sidebar.classList.remove('open');
    if (sidebarOverlay) sidebarOverlay.classList.remove('show');
    document.body.style.overflow = '';
  }

  if (sidebarToggle) sidebarToggle.addEventListener('click', () => {
    sidebar.classList.contains('open') ? closeSidebar() : openSidebar();
  });
  if (sidebarOverlay) sidebarOverlay.addEventListener('click', closeSidebar);

  /* Keyboard: Escape closes sidebar */
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeSidebar();
  });

  /* ── User Menu Dropdown ── */
  const userMenuBtn = document.getElementById('userMenuBtn');
  const userDropdown = document.getElementById('userDropdown');

  if (userMenuBtn && userDropdown) {
    userMenuBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      userDropdown.classList.toggle('open');
    });
    document.addEventListener('click', () => userDropdown.classList.remove('open'));
  }

  /* ── Flash Message Auto-Dismiss ── */
  const flashContainer = document.getElementById('flashContainer');
  if (flashContainer) {
    setTimeout(() => {
      Array.from(flashContainer.querySelectorAll('.flash')).forEach((el) => {
        el.style.transition = 'opacity .4s';
        el.style.opacity = '0';
        setTimeout(() => el.remove(), 400);
      });
    }, 5000);
  }

  /* ── Active sidebar link highlight (hash-based fallback) ── */
  const currentPath = window.location.pathname;
  document.querySelectorAll('.sidebar-link').forEach((link) => {
    const href = link.getAttribute('href');
    if (href && href !== '#' && currentPath.startsWith(href)) {
      link.classList.add('active');
    }
  });

  /* ── Date input min-date = today ── */
  const dateInputs = document.querySelectorAll('input[type="date"]');
  const today = new Date().toISOString().split('T')[0];
  dateInputs.forEach((inp) => {
    if (!inp.min) inp.min = today;
  });

  /* ── Lucide icons reinit on dynamic content ── */
  if (window.lucide) {
    window.lucide.createIcons();
  }

  /* ── 3D Perspective Card Tilt & Specular Sheen Engine ── */
  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!prefersReducedMotion) {
    // Auto-enhance KPI cards inside dashboards
    document.querySelectorAll('.page-content > div > div[style*="background:#fff"], .cat-card, .why-card, .sdg-vc, .step-card').forEach((el) => {
      if (!el.classList.contains('no-tilt') && el.offsetHeight < 360) {
        el.classList.add('card-3d');
      }
    });

    const tiltTargets = document.querySelectorAll('.card-3d, [data-tilt]');
    tiltTargets.forEach((card) => {
      const intensity = parseFloat(card.dataset.tiltIntensity || '7');
      card.addEventListener('mousemove', (e) => {
        const rect = card.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        const px = x / rect.width;
        const py = y / rect.height;
        const rx = (0.5 - py) * intensity;
        const ry = (px - 0.5) * intensity;
        card.style.setProperty('--mx', `${(px * 100).toFixed(1)}%`);
        card.style.setProperty('--my', `${(py * 100).toFixed(1)}%`);
        card.style.transform = `perspective(950px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) translateZ(6px)`;
      });
      card.addEventListener('mouseleave', () => {
        card.style.transform = 'perspective(950px) rotateX(0deg) rotateY(0deg) translateZ(0px)';
      });
    });

    /* ── 3D Scroll Reveal Observer ── */
    const revealEls = document.querySelectorAll('.reveal-3d');
    if (revealEls.length && 'IntersectionObserver' in window) {
      const obs = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
            obs.unobserve(entry.target);
          }
        });
      }, { threshold: 0.12 });
      revealEls.forEach((el) => obs.observe(el));
    } else {
      revealEls.forEach((el) => el.classList.add('is-visible'));
    }
  }

})();
