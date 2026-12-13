/**
 * Dia / Chromium MV3 Content Script
 * Mounts Nolan's floating amber orb + collapsible glassmorphic quick-inspect drawer inside
 * a CLOSED Shadow DOM (`z-index: 2147483647`) so host page CSS never corrupts HUD styling.
 */
import { extractPrunedDom, isDomainBlacklisted } from "./domPruner";
import { nolanHighlighter } from "./highlighter";

const HOST_ID = "nolan-shadow-host";

let drawerOpen = false;
let shadowRootRef: ShadowRoot | null = null;
let statusEl: HTMLSpanElement | null = null;
let outputEl: HTMLDivElement | null = null;
let drawerEl: HTMLDivElement | null = null;

function mountShadowHud() {
  if (document.getElementById(HOST_ID)) return;

  const host = document.createElement("div");
  host.id = HOST_ID;
  Object.assign(host.style, {
    position: "fixed",
    bottom: "20px",
    right: "20px",
    zIndex: "2147483647",
    pointerEvents: "none",
  });

  const shadow = host.attachShadow({ mode: "closed" });
  shadowRootRef = shadow;

  const style = document.createElement("style");
  style.textContent = `
    * { box-sizing: border-box; font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; }
    .wrap { display: flex; flex-direction: column; align-items: flex-end; gap: 10px; pointer-events: none; }
    .orb-btn {
      pointer-events: auto;
      width: 54px; height: 54px; border-radius: 9999px;
      border: 1.5px solid rgba(255, 174, 0, 0.78);
      background: radial-gradient(circle at 38% 35%, #FFF2CC 0%, #FFAE00 38%, #FF6A00 72%, #151822 100%);
      box-shadow: 0 0 24px rgba(255, 149, 0, 0.55), inset 0 0 12px rgba(255, 242, 204, 0.5);
      cursor: pointer; transition: transform 180ms ease, box-shadow 180ms ease;
    }
    .orb-btn:hover { transform: scale(1.08); box-shadow: 0 0 32px rgba(255, 174, 0, 0.85); }
    .drawer {
      pointer-events: auto;
      width: 340px; max-height: 440px;
      display: none; flex-direction: column;
      background: rgba(14, 17, 24, 0.92);
      border: 1px solid rgba(255, 174, 0, 0.35);
      border-radius: 16px;
      backdrop-filter: blur(18px);
      color: #F4F6FB;
      box-shadow: 0 16px 48px rgba(0, 0, 0, 0.55);
      overflow: hidden;
    }
    .drawer.open { display: flex; }
    .hdr {
      display: flex; align-items: center; justify-content: space-between;
      padding: 10px 14px; border-bottom: 1px solid rgba(255, 174, 0, 0.2);
      font-size: 12px; font-family: ui-monospace, monospace; color: #FFE6B3;
    }
    .body { padding: 12px 14px; overflow-y: auto; flex: 1; font-size: 12px; line-height: 1.5; color: #D7DCE8; }
    .actions { display: flex; gap: 6px; padding: 8px 14px; border-top: 1px solid rgba(255, 255, 255, 0.08); }
    .btn {
      flex: 1; padding: 7px 10px; border-radius: 8px; border: 1px solid rgba(255, 174, 0, 0.45);
      background: rgba(255, 149, 0, 0.16); color: #FFF2CC; font-size: 11px;
      font-family: ui-monospace, monospace; cursor: pointer;
    }
    .btn:hover { background: rgba(255, 149, 0, 0.30); }
    .btn-sec { border-color: rgba(148, 163, 184, 0.35); background: rgba(30, 36, 48, 0.7); color: #CBD5E1; }
    form { display: flex; gap: 6px; padding: 10px 14px; border-top: 1px solid rgba(255, 174, 0, 0.15); }
    input {
      flex: 1; padding: 7px 10px; border-radius: 8px; border: 1px solid rgba(148, 163, 184, 0.35);
      background: rgba(10, 13, 19, 0.9); color: #F8FAFC; font-size: 12px; outline: none;
    }
    input:focus { border-color: #FFAE00; }
  `;

  const wrap = document.createElement("div");
  wrap.className = "wrap";

  const drawer = document.createElement("div");
  drawer.className = "drawer";
  drawerEl = drawer;

  const hdr = document.createElement("div");
  hdr.className = "hdr";
  const titleSpan = document.createElement("span");
  titleSpan.textContent = "NOLAN · DIA OVERLAY";
  const stSpan = document.createElement("span");
  stSpan.textContent = "IDLE";
  statusEl = stSpan;
  hdr.append(titleSpan, stSpan);

  const body = document.createElement("div");
  body.className = "body";
  body.textContent = "Press Ctrl+Shift+N or type /inspect to analyze this page with Gemini + amber highlights.";
  outputEl = body;

  const actions = document.createElement("div");
  actions.className = "actions";
  const inspectBtn = document.createElement("button");
  inspectBtn.type = "button";
  inspectBtn.className = "btn";
  inspectBtn.textContent = "Inspect Page";
  inspectBtn.addEventListener("click", () => {
    void triggerQuickInspect("Summarize this page and highlight the most important elements.");
  });

  const clearBtn = document.createElement("button");
  clearBtn.type = "button";
  clearBtn.className = "btn btn-sec";
  clearBtn.textContent = "Clear Boxes";
  clearBtn.addEventListener("click", () => {
    nolanHighlighter.clear();
    if (statusEl) statusEl.textContent = "CLEARED";
  });
  actions.append(inspectBtn, clearBtn);

  const form = document.createElement("form");
  const input = document.createElement("input");
  input.type = "text";
  input.placeholder = "/inspect compare pricing plans...";
  const sendBtn = document.createElement("button");
  sendBtn.type = "submit";
  sendBtn.className = "btn";
  sendBtn.style.flex = "0 0 auto";
  sendBtn.textContent = "Run";
  form.append(input, sendBtn);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const val = input.value.trim();
    if (!val) return;
    input.value = "";
    const q = val.toLowerCase().startsWith("/inspect") ? val.slice(8).trim() || "Inspect this page." : val;
    void triggerQuickInspect(q);
  });

  drawer.append(hdr, body, actions, form);

  const orbBtn = document.createElement("button");
  orbBtn.type = "button";
  orbBtn.className = "orb-btn";
  orbBtn.title = "Toggle Nolan Overlay (Ctrl+Shift+N)";
  orbBtn.setAttribute("aria-label", "Toggle Nolan Holographic Overlay");
  orbBtn.addEventListener("click", () => toggleDrawer());

  wrap.append(drawer, orbBtn);
  shadow.append(style, wrap);
  document.documentElement.appendChild(host);
}

function toggleDrawer(force?: boolean) {
  drawerOpen = typeof force === "boolean" ? force : !drawerOpen;
  if (drawerEl) {
    drawerEl.classList.toggle("open", drawerOpen);
  }
}

async function triggerQuickInspect(query: string) {
  toggleDrawer(true);
  if (statusEl) statusEl.textContent = "INSPECTING...";
  if (outputEl) outputEl.textContent = "Extracting PII-scrubbed DOM + viewport screenshot...";

  try {
    const resp = await chrome.runtime.sendMessage({
      type: "RUN_PAGE_INSPECTION",
      query,
    });
    if (!resp || !resp.ok) {
      if (statusEl) statusEl.textContent = "NOTICE";
      if (outputEl) outputEl.textContent = resp?.error || "Open Nolan Side Panel to set GEMINI_API_KEY or connect local daemon.";
      return;
    }
    if (statusEl) statusEl.textContent = "READY";
    if (outputEl) outputEl.textContent = resp.markdownAnalysis || resp.summary || "Inspection complete.";
  } catch (err) {
    if (statusEl) statusEl.textContent = "ERROR";
    if (outputEl) outputEl.textContent = String(err);
  }
}

// Listen for commands from background service worker & side panel
chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  (async () => {
    try {
      if (message?.type === "TOGGLE_OVERLAY") {
        mountShadowHud();
        toggleDrawer();
        sendResponse({ ok: true, open: drawerOpen });
        return;
      }

      if (message?.type === "EXTRACT_DOM") {
        const storage = await chrome.storage.local.get("nolanBlacklistedDomains");
        const customBlacklist = Array.isArray(storage.nolanBlacklistedDomains) ? storage.nolanBlacklistedDomains : [];
        const bundle = await extractPrunedDom(document, { customBlacklist });
        sendResponse({ ok: true, bundle });
        return;
      }

      if (message?.type === "HIGHLIGHT_ELEMENTS") {
        const targets = Array.isArray(message.targets) ? message.targets : [];
        const count = nolanHighlighter.highlight(targets);
        if (statusEl) statusEl.textContent = `HIGHLIGHTED (${count})`;
        sendResponse({ ok: true, count });
        return;
      }

      if (message?.type === "CLEAR_HIGHLIGHTS") {
        nolanHighlighter.clear();
        sendResponse({ ok: true });
        return;
      }

      if (message?.type === "CLICK_ELEMENT") {
        const storage = await chrome.storage.local.get("nolanBlacklistedDomains");
        const customBlacklist = Array.isArray(storage.nolanBlacklistedDomains) ? storage.nolanBlacklistedDomains : [];
        if (isDomainBlacklisted(document.location?.href || "", customBlacklist)) {
          sendResponse({ ok: false, blocked: true, error: "Click blocked on privacy-blacklisted domain." });
          return;
        }
        const id = String(message.nolanId || "");
        const el = id ? (document.querySelector(`[data-nolan-id="${CSS.escape(id)}"]`) as HTMLElement | null) : null;
        if (!el) {
          sendResponse({ ok: false, error: `Element '${id}' not found.` });
          return;
        }
        el.click();
        sendResponse({ ok: true, clicked: id });
        return;
      }

      sendResponse({ ok: false, error: "Unknown message type" });
    } catch (err) {
      sendResponse({ ok: false, error: String(err) });
    }
  })();
  return true;
});

if (typeof document !== "undefined" && shadowRootRef === null) {
  mountShadowHud();
}
