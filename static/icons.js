/*
 * Shared line-icon set for the whole app -- replaces emoji everywhere.
 * Every icon is a hand-built stroke SVG (24x24 viewBox, currentColor stroke)
 * so it inherits whatever text color it's placed in (works automatically in
 * colored chips/badges) and stays crisp at any size, unlike emoji which
 * render as a fixed-size multicolor glyph that looks different per OS/
 * browser/font. No external icon font or CDN -- these are inline, so the
 * page stays self-contained and can't fail to load an icon.
 *
 * Usage:
 *   Icon('leaf', {size: 18})              -> returns an <svg> string
 *   <span data-icon="leaf" data-size="18"></span>  -> hydrated on page load
 *     by hydrateIcons() (called once from base.html) for static markup;
 *     JS-rendered template strings should call Icon(...) directly instead.
 */
const ICON_ATTRS = 'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"';

const ICONS = {
  grid: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>`,
  cart: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><circle cx="9" cy="20" r="1.4" fill="currentColor" stroke="none"/><circle cx="18" cy="20" r="1.4" fill="currentColor" stroke="none"/><path d="M2.5 3h2.4l2.1 11.4a2 2 0 0 0 2 1.6h8.2a2 2 0 0 0 2-1.6L21 7.5H6"/></svg>`,
  users: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><circle cx="9" cy="8" r="3.4"/><path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6"/><circle cx="17.5" cy="8.5" r="2.6"/><path d="M15.5 3.6a3.6 3.6 0 0 1 0 6.8"/><path d="M16 14.3c2.8.5 4.9 2.5 5.5 5.7"/></svg>`,
  flask: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M9.5 3h5"/><path d="M10.2 3v6.2L4.8 18a2.2 2.2 0 0 0 1.9 3.3h10.6a2.2 2.2 0 0 0 1.9-3.3l-5.4-8.8V3"/><path d="M7.3 15.5h9.4"/></svg>`,
  city: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M4 21V8.6L11 4v17"/><path d="M11 9h9v12"/><path d="M4 21h16"/><path d="M7.2 11.4h.01M7.2 14.6h.01M7.2 17.8h.01"/><path d="M14 12.2h1.6M14 15h1.6M14 17.8h1.6"/></svg>`,
  bot: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><rect x="4.5" y="9" width="15" height="10.5" rx="2.6"/><path d="M12 9V5.3"/><circle cx="12" cy="3.7" r="1.4"/><circle cx="9" cy="14" r="1.2" fill="currentColor" stroke="none"/><circle cx="15" cy="14" r="1.2" fill="currentColor" stroke="none"/><path d="M9 17.6h6"/><path d="M2.3 12.5v4M21.7 12.5v4"/></svg>`,
  gear: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><circle cx="12" cy="12" r="3.1"/><path d="M12 2.6v2.6M12 18.8v2.6M4.9 4.9l1.85 1.85M17.25 17.25l1.85 1.85M2.6 12h2.6M18.8 12h2.6M4.9 19.1l1.85-1.85M17.25 6.75l1.85-1.85"/></svg>`,
  leaf: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M4.5 19.5C3 12.5 7 5 19.5 4.5 20 17 12.5 21 4.5 19.5Z"/><path d="M5 19c3.6-4 7-7 12.8-13"/></svg>`,
  wheat: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M12 21V6.5"/><path d="M12 6.5C9.5 6.5 8.3 4.8 8.3 3M12 6.5c2.5 0 3.7-1.7 3.7-3.5"/><path d="M12 10.2C9.5 10.2 8.3 8.5 8.3 6.7M12 10.2c2.5 0 3.7-1.7 3.7-3.5"/><path d="M12 13.9c-2.5 0-3.7-1.7-3.7-3.5M12 13.9c2.5 0 3.7-1.7 3.7-3.5"/><path d="M9 21c0-1.6 1.3-2.6 3-2.6s3 1 3 2.6"/></svg>`,
  alertTriangle: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M12 3.5 22 20.5H2Z"/><path d="M12 9.6v4.4"/><circle cx="12" cy="17" r="0.15" fill="currentColor" stroke="currentColor" stroke-width="2.4"/></svg>`,
  droplet: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M12 3s7 7.6 7 12.2A7 7 0 0 1 5 15.2C5 10.6 12 3 12 3Z"/></svg>`,
  pin: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M12 21.5S5 14.4 5 9.5a7 7 0 0 1 14 0c0 4.9-7 12-7 12Z"/><circle cx="12" cy="9.5" r="2.4"/></svg>`,
  sun: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.4M12 19.1v2.4M4.6 4.6l1.7 1.7M17.7 17.7l1.7 1.7M2.5 12h2.4M19.1 12h2.4M4.6 19.4l1.7-1.7M17.7 6.3l1.7-1.7"/></svg>`,
  cloudRain: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M6.8 17.2a4.6 4.6 0 0 1 .6-9.1 5.6 5.6 0 0 1 10.7 1.4 3.8 3.8 0 0 1-.9 7.5H6.8Z"/><path d="M8.5 20.5 7.5 22M12.5 20.5l-1 1.5M16.5 20.5l-1 1.5"/></svg>`,
  cloudDrizzle: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M6.8 15.7a4.2 4.2 0 0 1 .5-8.3 5.1 5.1 0 0 1 9.8 1.3 3.5 3.5 0 0 1-.8 6.9H6.8Z"/><path d="M9 19v1.6M13 19v1.6M17 19v1.6"/></svg>`,
  checkCircle: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><circle cx="12" cy="12" r="9"/><path d="M8 12.3l2.6 2.6L16.3 9"/></svg>`,
  check: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M4.5 12.5l5 5L19.5 7"/></svg>`,
  refresh: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M20 11A8 8 0 0 0 6.3 6.3L4 8.6"/><path d="M4 3.6v5h5"/><path d="M4 13a8 8 0 0 0 13.7 4.7L20 15.4"/><path d="M20 20.4v-5h-5"/></svg>`,
  target: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.4" fill="currentColor" stroke="none"/></svg>`,
  palmTree: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M12 22V11"/><path d="M12 11c-3-3.6-7-3.2-9.5-1.2C4.6 12.4 8.4 12.6 12 11Z"/><path d="M12 11c3-3.6 7-3.2 9.5-1.2C19.4 12.4 15.6 12.6 12 11Z"/><path d="M12 11c-1-3.6.5-6.6 3-8"/><path d="M12 11c-2.5-2-3.6-4.8-3-8.4"/></svg>`,
  ruler: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><rect x="2.8" y="8.5" width="18.4" height="7" rx="1.4" transform="rotate(-8 12 12)"/><path d="M7 9.5l.7 2.5M11 8.8l.7 2.5M15 8l.7 2.5"/></svg>`,
  coins: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><ellipse cx="9" cy="7" rx="6" ry="3.3"/><path d="M3 7v4.6C3 13.4 5.7 15 9 15s6-1.6 6-3.4V7"/><path d="M3 11.6v4.6c0 1.8 2.7 3.4 6 3.4s6-1.6 6-3.4v-4.6"/><path d="M15 9.4c3.4.3 6 1.8 6 3.6s-2.6 3.3-6 3.6"/><path d="M15 16.2c3.4.3 6 1.8 6 3.6"/></svg>`,
  satellite: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><rect x="8.3" y="8.3" width="7.4" height="7.4" rx="1.2" transform="rotate(-45 12 12)"/><path d="M10.4 10.4l3.2 3.2"/><path d="M3.5 12c-1 1-1 2.6 0 3.6l2.2 2.2M12 20.5c-1 1-2.6 1-3.6 0l-2.2-2.2M20.5 12c1 1 1 2.6 0 3.6l-2.2 2.2M4.5 4.5l2 2M17.5 4.5l-2 2"/></svg>`,
  camera: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M4 8h3l1.6-2.4h6.8L17 8h3a1.6 1.6 0 0 1 1.6 1.6v8.8A1.6 1.6 0 0 1 20 20H4a1.6 1.6 0 0 1-1.6-1.6V9.6A1.6 1.6 0 0 1 4 8Z"/><circle cx="12" cy="13.4" r="3.6"/></svg>`,
  trendingUp: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M3 16.5 9.5 10l4 4L21 6.5"/><path d="M15.5 6.5H21v5.5"/></svg>`,
  trophy: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M7 4h10v6a5 5 0 0 1-10 0V4Z"/><path d="M7 5.5H4a3 3 0 0 0 3 5.5M17 5.5h3a3 3 0 0 1-3 5.5"/><path d="M12 15v3.2M9 21.5h6M9.5 18.2h5"/></svg>`,
  medal: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M7.5 2.5 10 9M16.5 2.5 14 9"/><circle cx="12" cy="15" r="6.5"/><path d="M12 11.7 13.1 14l2.5.4-1.8 1.8.4 2.5-2.2-1.2-2.2 1.2.4-2.5-1.8-1.8 2.5-.4Z"/></svg>`,
  brain: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M9.5 4.2a3 3 0 0 0-3 3v.6a3 3 0 0 0-1.5 5.6 3 3 0 0 0 2 5.1c.5 0 1-.1 1.4-.4A3 3 0 0 0 12 20V6.5a3 3 0 0 0-2.5-2.3Z"/><path d="M14.5 4.2a3 3 0 0 1 3 3v.6a3 3 0 0 1 1.5 5.6 3 3 0 0 1-2 5.1c-.5 0-1-.1-1.4-.4A3 3 0 0 1 12 20V6.5a3 3 0 0 1 2.5-2.3Z"/></svg>`,
  search: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><circle cx="10.5" cy="10.5" r="6.5"/><path d="M20 20l-4.8-4.8"/></svg>`,
  sprout: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M12 21v-8.5"/><path d="M12 12.5c0-3 2.2-5 5.5-5 .3 3.4-1.7 5.6-5.5 5"/><path d="M12 12.5c0-2.4-1.8-4-4.5-4-.2 2.8 1.5 4.5 4.5 4"/></svg>`,
  bug: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><rect x="8" y="8.5" width="8" height="9.5" rx="4"/><path d="M12 8.5V6M9.3 6.6 8 4.8M14.7 6.6 16 4.8M4 10.5l3.3 1.3M20 10.5l-3.3 1.3M4 16.5l3.6-1M20 16.5l-3.6-1M9.3 18.6 8 20.5M14.7 18.6l1.3 1.9"/></svg>`,
  phone: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><rect x="6.5" y="2.5" width="11" height="19" rx="2.2"/><path d="M10.5 18.3h3"/></svg>`,
  flame: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M12 21.5c-4 0-6.5-2.6-6.5-6 0-3 2-4.7 2.6-7.6 1 1 1.7 2 2 3.2.6-2.6-.2-5.4-2-7.6 4.8.9 8 5 8 9 0 .8-.2 1.5-.5 2.2.8-.5 1.4-1.4 1.6-2.6 1.4 1.4 1.8 3.4 1.8 4.4 0 2.7-2.5 5-7 5Z"/></svg>`,
  tree: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M12 22v-6.4"/><circle cx="12" cy="9" r="6"/></svg>`,
  cash: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><rect x="2.5" y="6.5" width="19" height="11" rx="1.8"/><circle cx="12" cy="12" r="3"/><path d="M5.5 9v.01M18.5 15v.01"/></svg>`,
  arrowRight: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M4 12h16M13 5.5 19.5 12 13 18.5"/></svg>`,
  star: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M12 2.8l2.7 5.9 6.3.7-4.7 4.4 1.3 6.3L12 16.9l-5.6 3.2 1.3-6.3-4.7-4.4 6.3-.7Z"/></svg>`,
  chart: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M4 20V10M11 20V4M18 20v-7"/><path d="M2.5 20h19"/></svg>`,
  building: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><rect x="5" y="3" width="14" height="18" rx="1.4"/><path d="M9 7h1.2M13.8 7H15M9 11.2h1.2M13.8 11.2H15M9 15.4h1.2M13.8 15.4H15"/><path d="M10.5 21v-3.2h3V21"/></svg>`,
  document: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M6.5 2.5h8l4 4v14.5a1 1 0 0 1-1 1h-11a1 1 0 0 1-1-1V3.5a1 1 0 0 1 1-1Z"/><path d="M14 2.5V7h4.5"/><path d="M8.3 12h7.4M8.3 15.3h7.4M8.3 18.6h4.5"/></svg>`,
  clipboardCheck: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><rect x="5.5" y="4" width="13" height="17" rx="1.6"/><rect x="9" y="2.2" width="6" height="3.2" rx="1"/><path d="M9 13l2.1 2.1L15.5 11"/></svg>`,
  expand: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M9 3H3v6M15 3h6v6M9 21H3v-6M15 21h6v-6"/></svg>`,
  collapse: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M4 9h5V4M20 9h-5V4M4 15h5v5M20 15h-5v5"/></svg>`,
  scale: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M12 3v18M8 21h8"/><path d="M12 6H5M12 6h7"/><path d="M5 6 2.6 11.2a2.6 2.6 0 0 0 4.8 0Z"/><path d="M19 6l-2.4 5.2a2.6 2.6 0 0 0 4.8 0Z"/></svg>`,
  berry: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><circle cx="12" cy="14.5" r="6"/><path d="M12 8.5V5.3"/><path d="M12 5.3c1.4-1.5 3-1.6 4.2-.7"/></svg>`,
  backpack: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><rect x="5.5" y="8" width="13" height="13" rx="2.6"/><path d="M9 8V6.3a3 3 0 0 1 6 0V8"/><rect x="9" y="11.2" width="6" height="4" rx="1"/><path d="M5.5 12.5H4M18.5 12.5H20"/></svg>`,
  broadcast: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><circle cx="12" cy="18.5" r="1.3" fill="currentColor" stroke="none"/><path d="M8.6 15a4.8 4.8 0 0 1 6.8 0"/><path d="M5.6 12a9 9 0 0 1 12.8 0"/></svg>`,
  scissors: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><circle cx="6" cy="6.3" r="2.3"/><circle cx="6" cy="17.7" r="2.3"/><path d="M20 5 7.6 12M20 19l-12.4-7"/></svg>`,
  spray: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><path d="M4.5 12h5.5l2-3h3.5"/><path d="M13.5 12.5 17 9"/><path d="M17.5 6.5l1 .1.1 1M19.5 10.5l1 .1.1 1M15.5 4.5l1 .1.1 1"/></svg>`,
  chevronDown: `<svg viewBox="0 0 24 24" ${ICON_ATTRS}><polyline points="6 9 12 15 18 9"/></svg>`,
};

function Icon(name, opts) {
  opts = opts || {};
  const size = opts.size || 18;
  const cls = opts.class || "";
  const svg = ICONS[name];
  if (!svg) return "";
  return svg.replace(
    "<svg ",
    `<svg class="ic ${cls}" style="width:${size}px;height:${size}px;flex-shrink:0;display:inline-block;vertical-align:-0.2em;" `
  );
}

function hydrateIcons(root) {
  (root || document).querySelectorAll("[data-icon]").forEach((el) => {
    const name = el.getAttribute("data-icon");
    const size = parseInt(el.getAttribute("data-size") || "18", 10);
    el.innerHTML = Icon(name, { size });
  });
}

document.addEventListener("DOMContentLoaded", () => hydrateIcons());

/*
 * Custom dropdown -- replaces the look of a native <select> popup (which
 * can't be restyled cross-browser: square corners, OS-default blue
 * highlight, no control over shadow/animation) with a floating rounded
 * card that matches the rest of the UI. The original <select> is kept in
 * the DOM (hidden) as the source of truth: its .value, its "change" event,
 * and any code elsewhere that reads/sets it all keep working untouched --
 * this only swaps what's rendered on top of it.
 */
function enhanceSelect(select) {
  if (!select || select.dataset.csEnhanced) return;
  select.dataset.csEnhanced = "1";

  const wrap = select.parentElement;
  wrap.classList.add("cs-wrap");

  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "cs-trigger";
  const labelSpan = document.createElement("span");
  labelSpan.className = "cs-trigger-label";
  const chevron = document.createElement("span");
  chevron.className = "cs-chevron";
  chevron.innerHTML = Icon("chevronDown", { size: 14 });
  trigger.appendChild(labelSpan);
  trigger.appendChild(chevron);

  const panel = document.createElement("div");
  panel.className = "cs-panel";
  panel.setAttribute("role", "listbox");

  select.style.display = "none";
  select.insertAdjacentElement("afterend", panel);
  select.insertAdjacentElement("afterend", trigger);

  function syncLabel() {
    const opt = select.options[select.selectedIndex];
    labelSpan.textContent = opt ? opt.text : "";
  }

  function onOutsideClick(e) {
    if (!wrap.contains(e.target)) closePanel();
  }
  function onEscape(e) {
    if (e.key === "Escape") closePanel();
  }

  function closePanel() {
    panel.classList.remove("open");
    trigger.classList.remove("open");
    panel.style.left = "";
    document.removeEventListener("click", onOutsideClick);
    document.removeEventListener("keydown", onEscape);
  }

  function buildPanel() {
    panel.innerHTML = "";
    Array.from(select.options).forEach((opt) => {
      const row = document.createElement("div");
      row.className = "cs-option" + (opt.selected ? " selected" : "");
      row.setAttribute("role", "option");
      row.textContent = opt.text;
      row.addEventListener("click", () => {
        select.value = opt.value;
        syncLabel();
        select.dispatchEvent(new Event("change", { bubbles: true }));
        closePanel();
      });
      panel.appendChild(row);
    });
  }

  function openPanel() {
    buildPanel();
    panel.classList.add("open");
    trigger.classList.add("open");
    requestAnimationFrame(() => {
      const rect = panel.getBoundingClientRect();
      const overflowRight = rect.right - (window.innerWidth - 8);
      if (overflowRight > 0) panel.style.left = `${-overflowRight}px`;
    });
    document.addEventListener("click", onOutsideClick);
    document.addEventListener("keydown", onEscape);
  }

  trigger.addEventListener("click", (e) => {
    e.stopPropagation();
    if (panel.classList.contains("open")) closePanel();
    else openPanel();
  });

  syncLabel();
  select.__csSync = syncLabel;
}

/* Call after programmatically changing a select's .value (e.g. inserting a
   "your location" option) so the custom trigger's label stays in sync --
   only needed when the value is set without a real "change" event. */
function refreshCustomSelect(select) {
  if (typeof select === "string") select = document.getElementById(select);
  if (select && select.__csSync) select.__csSync();
}
