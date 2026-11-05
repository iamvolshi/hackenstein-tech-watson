const STORAGE_KEY = 'sherlock-theme';

function getStoredTheme() {
    try { return localStorage.getItem(STORAGE_KEY); } catch { return null; }
}

function getSystemTheme() {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function getEffectiveTheme(preference) {
    const pref = preference || getStoredTheme() || 'system';
    if (pref === 'system') return getSystemTheme();
    return pref;
}

function updateSelector(theme) {
    document.querySelectorAll('.theme-option').forEach(el => {
        el.classList.toggle('active', el.dataset.theme === theme);
    });
}

function applyTheme(preference) {
    const effective = getEffectiveTheme(preference);
    document.documentElement.setAttribute('data-theme', effective);
    try { localStorage.setItem(STORAGE_KEY, preference); } catch {}
    updateSelector(preference);
}

function setTheme(preference) {
    applyTheme(preference);
}

function initTheme() {
    const stored = getStoredTheme() || 'system';
    applyTheme(stored);
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
        const current = getStoredTheme() || 'system';
        if (current === 'system') {
            applyTheme('system');
        }
    });
}

function handleThemeSelectorClick(event) {
    const option = event.target.closest('.theme-option');
    if (!option) return;
    const theme = option.dataset.theme;
    if (!theme) return;
    setTheme(theme);
}

export { initTheme, setTheme, getEffectiveTheme, handleThemeSelectorClick };
