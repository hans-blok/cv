// Het open/dicht-gedrag van de uitklapblokken zit in <details>/<summary> zelf.
// Dit script opent alleen het blok waar een link met #anker naar wijst
// (bij het laden van de pagina en bij een wijziging van het anker).
function openAnker() {
  const id = decodeURIComponent(location.hash.slice(1));
  const target = id && document.getElementById(id);
  if (!target) return;
  let opened = false;
  for (let d = target.closest('details'); d; d = d.parentElement && d.parentElement.closest('details')) {
    if (!d.open) { d.open = true; opened = true; }
  }
  if (opened) target.scrollIntoView();
}

document.addEventListener('DOMContentLoaded', openAnker);
window.addEventListener('hashchange', openAnker);
