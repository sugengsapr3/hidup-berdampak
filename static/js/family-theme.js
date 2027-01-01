(function () {
 'use strict';
 document.documentElement.dataset.hbTheme = 'signature-2027';
 function apply() {
   const meta = document.querySelector('meta[name="theme-color"]');
   if (meta) meta.setAttribute('content', '#18181B');
 }
 document.addEventListener('DOMContentLoaded', apply);
})();
