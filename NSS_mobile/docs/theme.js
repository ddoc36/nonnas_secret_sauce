// Light or dark, before the page is drawn. The button that changes it is in app.js.
try { if (localStorage.getItem("nss_theme") === "light") document.documentElement.dataset.theme = "light"; } catch {}
