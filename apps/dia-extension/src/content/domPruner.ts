/**
 * Token-Efficient DOM / Accessibility Pruner + Local PII & Domain Redactor (PRD 1 & 2)
 * - Blocks user-blacklisted or default sensitive banking/auth domains BEFORE extraction
 * - Strips <script>, <style>, <noscript>, raw <svg> paths, and hidden nodes
 * - Redacts <input type="password">, credit card fields, SSNs, JWTs, and API keys locally
 * - Tags interactive controls, headings, and tables with `data-nolan-id` in rAF batches
 */

export interface PrunedElement {
  nolanId: string;
  tag: string;
  role?: string;
  text: string;
  href?: string;
  inputType?: string;
}

export interface PrunedPageBundle {
  blocked: boolean;
  blockedReason?: string;
  url: string;
  title: string;
  selection: string;
  elements: PrunedElement[];
  tables: string[];
  textOutline: string;
  redactionsApplied: number;
}

export const DEFAULT_BLACKLISTED_DOMAINS: string[] = [
  "chase.com",
  "bankofamerica.com",
  "wellsfargo.com",
  "citibank.com",
  "capitalone.com",
  "paypal.com",
  "venmo.com",
  "accounts.google.com",
  "login.microsoftonline.com",
  "1password.com",
  "bitwarden.com",
];

const SENSITIVE_PATTERNS: RegExp[] = [
  /\b(?:\d[ -]*?){13,19}\b/g,                                // Credit card numbers
  /\b\d{3}-\d{2}-\d{4}\b/g,                                  // SSN
  /\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/g, // JWT tokens
  /\b(?:AIza[0-9A-Za-z_-]{30,60}|sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,})\b/g, // API keys / PATs
  /Bearer\s+[A-Za-z0-9\-._~+/]+=*/gi,                        // Bearer tokens
];

const SENSITIVE_AUTOCOMPLETE = new Set([
  "current-password",
  "new-password",
  "cc-number",
  "cc-csc",
  "cc-exp",
  "cc-exp-month",
  "cc-exp-year",
]);

export function isDomainBlacklisted(urlStr: string, customBlacklist: string[] = []): boolean {
  try {
    const host = new URL(urlStr).hostname.toLowerCase();
    const list = [...DEFAULT_BLACKLISTED_DOMAINS, ...customBlacklist.map((d) => d.trim().toLowerCase()).filter(Boolean)];
    return list.some((domain) => host === domain || host.endsWith(`.${domain}`));
  } catch {
    return false;
  }
}

export function scrubSensitiveText(text: string): { clean: string; count: number } {
  let clean = text;
  let count = 0;
  for (const pat of SENSITIVE_PATTERNS) {
    clean = clean.replace(pat, () => {
      count += 1;
      return "[NOLAN_REDACTED]";
    });
  }
  return { clean, count };
}

function isSensitiveInput(el: Element): boolean {
  if (el.tagName === "INPUT") {
    const inp = el as HTMLInputElement;
    const t = (inp.type || "").toLowerCase();
    const ac = (inp.getAttribute("autocomplete") || "").toLowerCase();
    const name = `${inp.name || ""} ${inp.id || ""}`.toLowerCase();
    if (t === "password" || SENSITIVE_AUTOCOMPLETE.has(ac)) return true;
    if (/(password|passwd|cvv|cvc|cardnum|credit.?card|ssn|secret|token)/i.test(name)) return true;
  }
  return false;
}

function isNodeVisible(el: Element): boolean {
  if (typeof window === "undefined") return true;
  const htmlEl = el as HTMLElement;
  if (htmlEl.hidden || htmlEl.getAttribute("aria-hidden") === "true") return false;
  try {
    const style = window.getComputedStyle(htmlEl);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") return false;
  } catch {
    // jsdom fallback
  }
  return true;
}

async function batchTagElements(targets: Element[]): Promise<void> {
  const BATCH = 25;
  for (let i = 0; i < targets.length; i += BATCH) {
    const slice = targets.slice(i, i + BATCH);
    await new Promise<void>((resolve) => {
      const apply = () => {
        slice.forEach((el, offset) => {
          el.setAttribute("data-nolan-id", `nolan-${i + offset + 1}`);
        });
        resolve();
      };
      if (typeof requestAnimationFrame === "function") {
        requestAnimationFrame(apply);
      } else {
        apply();
      }
    });
  }
}

/**
 * Extracts a lightweight, token-efficient, PII-redacted page bundle from `doc`.
 */
export async function extractPrunedDom(
  doc: Document = document,
  options: { customBlacklist?: string[]; maxElements?: number; maxOutlineChars?: number } = {}
): Promise<PrunedPageBundle> {
  const url = doc.location?.href || "about:blank";
  const title = doc.title || "Untitled Page";

  if (isDomainBlacklisted(url, options.customBlacklist)) {
    return {
      blocked: true,
      blockedReason: `Domain blocked by Nolan privacy guard (${new URL(url).hostname}).`,
      url,
      title,
      selection: "",
      elements: [],
      tables: [],
      textOutline: "",
      redactionsApplied: 0,
    };
  }

  const maxElements = options.maxElements ?? 120;
  const maxOutlineChars = options.maxOutlineChars ?? 10000;
  let redactions = 0;

  // Collect candidate semantic landmarks, headings, tables, and interactive controls
  const selector =
    "h1,h2,h3,a,button,input,select,textarea,table,article,section,main,[role='button'],[role='tab'],[role='link']";
  const rawNodes = Array.from(doc.querySelectorAll(selector)).filter((el) => {
    if (el.closest("#nolan-shadow-host")) return false;
    if (el.closest("script,style,noscript,svg,template")) return false;
    if (isSensitiveInput(el)) {
      redactions += 1;
      return false;
    }
    return isNodeVisible(el);
  });

  // Clear stale data-nolan-id tags from prior inspections so element IDs never collide
  doc.querySelectorAll("[data-nolan-id]").forEach((el) => el.removeAttribute("data-nolan-id"));

  const bounded = rawNodes.slice(0, maxElements);
  await batchTagElements(bounded);

  const elements: PrunedElement[] = [];
  const tables: string[] = [];

  for (let i = 0; i < bounded.length; i++) {
    const el = bounded[i];
    const nolanId = el.getAttribute("data-nolan-id") || `nolan-${i + 1}`;
    const tag = el.tagName.toLowerCase();

    if (tag === "table") {
      const rows = Array.from(el.querySelectorAll("tr"))
        .slice(0, 20)
        .map((tr) =>
          Array.from(tr.querySelectorAll("th,td"))
            .map((cell) => scrubSensitiveText((cell.textContent || "").replace(/\s+/g, " ").trim()))
            .map((r) => {
              redactions += r.count;
              return r.clean;
            })
            .join(" | ")
        )
        .filter(Boolean);
      if (rows.length > 0) {
        tables.push(`[${nolanId}] TABLE:\n${rows.join("\n")}`);
      }
    }

    const rawText = (el.textContent || (el as HTMLInputElement).placeholder || el.getAttribute("aria-label") || "")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 220);

    const scrubbed = scrubSensitiveText(rawText);
    redactions += scrubbed.count;

    if (!scrubbed.clean && tag !== "input" && tag !== "select" && tag !== "textarea") continue;

    elements.push({
      nolanId,
      tag,
      role: el.getAttribute("role") || undefined,
      text: scrubbed.clean,
      href: tag === "a" ? (el as HTMLAnchorElement).href : undefined,
      inputType: tag === "input" ? (el as HTMLInputElement).type : undefined,
    });
  }

  // Pruned visible text outline (excluding scripts/styles/svgs/sensitive inputs)
  const clone = doc.body ? (doc.body.cloneNode(true) as HTMLElement) : null;
  let outline = "";
  if (clone) {
    clone
      .querySelectorAll(
        "script,style,noscript,svg,template,#nolan-shadow-host,[hidden],[aria-hidden='true'],input[type='password'],input[autocomplete^='cc-'],input[name*='cvv' i],input[name*='ssn' i],input[name*='card' i]"
      )
      .forEach((n) => n.remove());
    const rawBody = (clone.textContent || "").replace(/\s+/g, " ").trim().slice(0, maxOutlineChars);
    const scrubbedBody = scrubSensitiveText(rawBody);
    redactions += scrubbedBody.count;
    outline = scrubbedBody.clean;
  }

  const rawSelection = (typeof window !== "undefined" ? window.getSelection()?.toString() || "" : "").trim().slice(0, 1500);
  const scrubbedSel = scrubSensitiveText(rawSelection);
  redactions += scrubbedSel.count;

  return {
    blocked: false,
    url,
    title,
    selection: scrubbedSel.clean,
    elements,
    tables,
    textOutline: outline,
    redactionsApplied: redactions,
  };
}
