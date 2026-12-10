// Shared UI behavior only. No authentication or business logic.
document.addEventListener('DOMContentLoaded', () => {
    const toggle = document.querySelector('[data-menu-toggle]');
    const sidebar = document.getElementById('app-sidebar');
    if (!toggle || !sidebar) return;
    toggle.addEventListener('click', () => {
        const open = sidebar.classList.toggle('is-open');
        toggle.setAttribute('aria-expanded', String(open));
    });
});
