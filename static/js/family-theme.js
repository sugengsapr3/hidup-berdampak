(function () {
  'use strict';
  const root = document.documentElement;
  const themes = ['burgundy', 'lavender', 'rose', 'black', 'gray', 'mocha', 'green'];
  const storageKey = 'hb-family-theme-v1';
  const fallback = themes.includes(root.dataset.hbDefaultTheme) ? root.dataset.hbDefaultTheme : 'burgundy';
  let preference = null;
  try { preference = localStorage.getItem(storageKey); } catch (_) {}
  if (!themes.includes(preference)) preference = null;

  function apply() {
    const theme = preference || fallback;
    root.dataset.hbTheme = theme;
    const select = document.getElementById('hb-theme-select');
    if (select) select.value = theme;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      const color = getComputedStyle(root).getPropertyValue('--hb-bg').trim();
      if (color) meta.setAttribute('content', color);
    }
  }

  root.dataset.hbTheme = preference || fallback;
  document.addEventListener('DOMContentLoaded', function () {
    const select = document.getElementById('hb-theme-select');
    if (select) {
      select.closest('.hb-theme-bar').hidden = false;
      select.addEventListener('change', function () {
        preference = themes.includes(select.value) ? select.value : null;
        try {
          if (preference) localStorage.setItem(storageKey, preference);
          else localStorage.removeItem(storageKey);
        } catch (_) {}
        apply();
      });
    }
    apply();
  });
  window.addEventListener('storage', function (event) {
    if (event.key !== storageKey && event.key !== null) return;
    preference = themes.includes(event.newValue) ? event.newValue : null;
    apply();
  });
})();
