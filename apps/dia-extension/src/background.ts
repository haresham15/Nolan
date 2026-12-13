/**
 * Stateless Manifest V3 Service Worker for Nolan Dia Extension
 * - Configures sidePanel behavior (`openPanelOnActionClick: true`)
 * - Handles Ctrl+Shift+N command toggle
 * - Captures JPEG viewport screenshots (`chrome.tabs.captureVisibleTab`)
 * - Bridges active tab inspection & highlighting between Side Panel, Content Script, and local Neon WS (/ws/dia)
 */
import { isDomainBlacklisted } from "./content/domPruner";
import { inspectPageWithGemini } from "./inspector/geminiInspector";

const NEON_WS_URL = "ws://127.0.0.1:8420/ws/dia";
const RECONNECT_ALARM = "nolan-neon-reconnect";
let neonSocket: WebSocket | null = null;

async function initSidePanelBehavior(): Promise<void> {
  try {
    await chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
  } catch (err) {
    console.warn("[Nolan SW] sidePanel.setPanelBehavior error:", err);
  }
}

async function getActiveTab(): Promise<chrome.tabs.Tab | null> {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  return tab || null;
}

async function getCustomBlacklist(): Promise<string[]> {
  const { nolanBlacklistedDomains } = await chrome.storage.local.get("nolanBlacklistedDomains");
  return Array.isArray(nolanBlacklistedDomains) ? nolanBlacklistedDomains : [];
}

async function captureActiveTabBundle(includeScreenshot: boolean = true) {
  const tab = await getActiveTab();
  if (!tab?.id || !tab.windowId) {
    return { ok: false, error: "No active browser tab found." };
  }

  // Enforce domain privacy blacklist BEFORE extracting DOM or capturing any screenshot
  const customBlacklist = await getCustomBlacklist();
  if (tab.url && isDomainBlacklisted(tab.url, customBlacklist)) {
    return {
      ok: false,
      blocked: true,
      error: `Domain blocked by Nolan privacy guard (${new URL(tab.url).hostname}).`,
      screenshotJpegB64: null,
    };
  }

  let domResp: { ok?: boolean; bundle?: Record<string, unknown>; error?: string } | null = null;
  try {
    domResp = await chrome.tabs.sendMessage(tab.id, { type: "EXTRACT_DOM" });
  } catch {
    return { ok: false, error: "Cannot inspect restricted browser page (chrome:// or extension page)." };
  }

  // Never capture a screenshot if the content script flagged the page as privacy-blocked
  if (domResp?.bundle && (domResp.bundle as { blocked?: boolean }).blocked === true) {
    return {
      ok: false,
      blocked: true,
      error: String((domResp.bundle as { blockedReason?: string }).blockedReason || "Domain blocked by privacy policy."),
      bundle: domResp.bundle,
      screenshotJpegB64: null,
    };
  }

  let screenshotJpegB64: string | null = null;
  if (includeScreenshot) {
    try {
      const dataUrl = await chrome.tabs.captureVisibleTab(tab.windowId, { format: "jpeg", quality: 72 });
      screenshotJpegB64 = dataUrl.replace(/^data:image\/jpeg;base64,/, "");
    } catch (err) {
      console.warn("[Nolan SW] Screenshot capture skipped:", err);
    }
  }

  return {
    ok: Boolean(domResp?.ok),
    tabId: tab.id,
    url: tab.url || "",
    title: tab.title || "",
    bundle: domResp?.bundle || null,
    screenshotJpegB64,
  };
}

function ensureNeonBridge(): void {
  if (neonSocket && (neonSocket.readyState === WebSocket.OPEN || neonSocket.readyState === WebSocket.CONNECTING)) {
    return;
  }
  try {
    const ws = new WebSocket(NEON_WS_URL);
    neonSocket = ws;
    ws.onmessage = async (ev) => {
      try {
        const msg = JSON.parse(String(ev.data));
        const reqId = msg.request_id;
        const action = msg.action;
        const params = msg.params || {};
        let result: Record<string, unknown> = { ok: false, error: `Unsupported action ${action}` };

        if (action === "INSPECT_ACTIVE_TAB") {
          result = await captureActiveTabBundle(Boolean(params.includeScreenshot ?? true));
        } else if (action === "HIGHLIGHT_ELEMENTS") {
          const tab = await getActiveTab();
          if (tab?.id) {
            const ids: string[] = Array.isArray(params.ids) ? params.ids : [];
            const note = String(params.note || "");
            result = await chrome.tabs.sendMessage(tab.id, {
              type: "HIGHLIGHT_ELEMENTS",
              targets: ids.map((id) => ({ nolanId: id, label: note })),
            });
          }
        } else if (action === "CLICK_ELEMENT") {
          const tab = await getActiveTab();
          const customBlacklist = await getCustomBlacklist();
          if (tab?.url && isDomainBlacklisted(tab.url, customBlacklist)) {
            result = { ok: false, blocked: true, error: "Click blocked on privacy-blacklisted domain." };
          } else if (tab?.id) {
            result = await chrome.tabs.sendMessage(tab.id, {
              type: "CLICK_ELEMENT",
              nolanId: String(params.nolanId || ""),
            });
          }
        }

        if (reqId && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ request_id: reqId, result }));
        }
      } catch (err) {
        console.warn("[Nolan SW] Neon RPC error:", err);
      }
    };
    ws.onclose = () => {
      if (neonSocket === ws) neonSocket = null;
      void chrome.alarms.create(RECONNECT_ALARM, { delayInMinutes: 0.5 });
    };
  } catch {
    neonSocket = null;
  }
}

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === RECONNECT_ALARM) {
    ensureNeonBridge();
  }
});

chrome.runtime.onInstalled.addListener(async () => {
  await initSidePanelBehavior();
  await chrome.alarms.create(RECONNECT_ALARM, { periodInMinutes: 1 });
  ensureNeonBridge();
});

chrome.runtime.onStartup.addListener(async () => {
  await initSidePanelBehavior();
  await chrome.alarms.create(RECONNECT_ALARM, { periodInMinutes: 1 });
  ensureNeonBridge();
});

chrome.commands.onCommand.addListener(async (command) => {
  if (command === "toggle-nolan-overlay") {
    const tab = await getActiveTab();
    if (tab?.id) {
      try {
        await chrome.tabs.sendMessage(tab.id, { type: "TOGGLE_OVERLAY" });
      } catch {
        // Fallback: open side panel on restricted pages
        if (tab.windowId) await chrome.sidePanel.open({ windowId: tab.windowId });
      }
    }
  }
});

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  (async () => {
    try {
      ensureNeonBridge();

      if (message?.type === "INSPECT_ACTIVE_TAB") {
        const res = await captureActiveTabBundle(Boolean(message.includeScreenshot ?? true));
        sendResponse(res);
        return;
      }

      if (message?.type === "HIGHLIGHT_ELEMENTS") {
        const tab = await getActiveTab();
        if (!tab?.id) {
          sendResponse({ ok: false, error: "No active tab." });
          return;
        }
        const res = await chrome.tabs.sendMessage(tab.id, {
          type: "HIGHLIGHT_ELEMENTS",
          targets: message.targets || [],
        });
        sendResponse(res);
        return;
      }

      if (message?.type === "CLEAR_HIGHLIGHTS") {
        const tab = await getActiveTab();
        if (tab?.id) {
          await chrome.tabs.sendMessage(tab.id, { type: "CLEAR_HIGHLIGHTS" });
        }
        sendResponse({ ok: true });
        return;
      }

      if (message?.type === "RUN_PAGE_INSPECTION") {
        const { nolanGeminiApiKey } = await chrome.storage.local.get("nolanGeminiApiKey");
        const apiKey = typeof nolanGeminiApiKey === "string" ? nolanGeminiApiKey.trim() : "";
        if (!apiKey) {
          sendResponse({ ok: false, error: "Set GEMINI_API_KEY in the Nolan Side Panel settings first." });
          return;
        }

        const captured = await captureActiveTabBundle(true);
        if (!captured.ok || !captured.bundle) {
          sendResponse({ ok: false, error: captured.error || "Unable to inspect this tab." });
          return;
        }

        const analysis = await inspectPageWithGemini({
          apiKey,
          query: String(message.query || "Inspect this page."),
          bundle: captured.bundle as never,
          screenshotJpegB64: captured.screenshotJpegB64,
        });

        if (captured.tabId && analysis.highlights.length > 0) {
          await chrome.tabs.sendMessage(captured.tabId, {
            type: "HIGHLIGHT_ELEMENTS",
            targets: analysis.highlights.map((h) => ({ nolanId: h.nolanId, label: h.label })),
          });
        }
        sendResponse({ ok: true, ...analysis });
        return;
      }

      sendResponse({ ok: false, error: "Unhandled message type." });
    } catch (err) {
      sendResponse({ ok: false, error: String(err) });
    }
  })();
  return true;
});
