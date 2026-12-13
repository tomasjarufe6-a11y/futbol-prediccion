// Tema claro/oscuro y menú móvil.
type Theme = 'light' | 'dark';

function currentTheme(): Theme {
  return document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light';
}

function paintToggle(btn: HTMLElement, t: Theme): void {
  btn.setAttribute('aria-label', t === 'dark' ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro');
  btn.querySelector('.theme-icon-sun')?.classList.toggle('hidden', t !== 'dark');
  btn.querySelector('.theme-icon-moon')?.classList.toggle('hidden', t === 'dark');
}

export function initChrome(): void {
  const toggle = document.querySelector<HTMLElement>('[data-theme-toggle]');
  if (toggle) {
    paintToggle(toggle, currentTheme());
    toggle.addEventListener('click', () => {
      const next: Theme = currentTheme() === 'dark' ? 'light' : 'dark';
      document.documentElement.dataset.theme = next;
      try { localStorage.setItem('theme', next); } catch { /* sin almacenamiento */ }
      paintToggle(toggle, next);
      window.dispatchEvent(new CustomEvent('themechange', { detail: next }));
    });
  }

  const menuBtn = document.querySelector<HTMLButtonElement>('[data-menu-toggle]');
  const menu = document.getElementById('menu-movil');
  const label = menuBtn?.querySelector('[data-menu-label]');
  if (menuBtn && menu) {
    const set = (open: boolean) => {
      menu.hidden = !open;
      menuBtn.setAttribute('aria-expanded', String(open));
      if (label) label.textContent = open ? 'Cerrar' : 'Menú';
      document.body.style.overflow = open ? 'hidden' : '';
    };
    menuBtn.addEventListener('click', () => set(menu.hasAttribute("hidden")));
    document.addEventListener('keydown', (e) => {
      if (e.key === "Escape" && !menu.hasAttribute("hidden")) { set(false); menuBtn.focus(); }
    });
    window.matchMedia('(min-width: 1280px)').addEventListener('change', (e) => { if (e.matches) set(false); });
  }
}
