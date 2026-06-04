/* Page-shell helper: every authenticated page includes this after common.js
 * and calls MA.page({ active: "<navKey>" }). It bootstraps auth (redirects to
 * login if needed), renders the nav, and wires i18n. */

MA.page = function ({ active }) {
  document.body.classList.add("min-h-screen", "bg-bg", "font-sans", "text-slate-800");
  // boot() is async (loads /me); page-specific data calls can run in parallel
  // because MA.token is already available synchronously from localStorage.
  MA.boot(active);
};
