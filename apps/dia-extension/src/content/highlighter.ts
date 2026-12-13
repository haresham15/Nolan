/**
 * Amber Holographic Page Element Highlighter (`data-nolan-id`)
 * Renders non-interactive amber bounding boxes (#FF9500 / #FFF2CC) over inspected targets
 * tracked smoothly via requestAnimationFrame and dismissed cleanly via Esc or clear().
 */

export interface HighlightTarget {
  nolanId: string;
  label?: string;
}

const OVERLAY_ID = "nolan-highlight-layer";

class NolanHighlighter {
  private container: HTMLDivElement | null = null;
  private activeTargets: HighlightTarget[] = [];
  private rafId: number | null = null;
  private keyListenerBound = false;

  private ensureContainer(): HTMLDivElement {
    if (this.container && document.documentElement.contains(this.container)) {
      return this.container;
    }
    const div = document.createElement("div");
    div.id = OVERLAY_ID;
    Object.assign(div.style, {
      position: "fixed",
      inset: "0",
      pointerEvents: "none",
      zIndex: "2147483645",
      overflow: "hidden",
    });
    document.documentElement.appendChild(div);
    this.container = div;
    return div;
  }

  highlight(targets: HighlightTarget[]): number {
    this.clear();
    if (!targets.length) return 0;
    this.activeTargets = targets;

    const firstEl = document.querySelector(`[data-nolan-id="${CSS.escape(targets[0].nolanId)}"]`);
    if (firstEl && typeof firstEl.scrollIntoView === "function") {
      firstEl.scrollIntoView({ behavior: "smooth", block: "center" });
    }

    this.renderFrame();

    if (!this.keyListenerBound) {
      this.keyListenerBound = true;
      window.addEventListener("keydown", this.handleEsc);
      window.addEventListener("scroll", this.scheduleRender, true);
      window.addEventListener("resize", this.scheduleRender);
    }
    return this.activeTargets.length;
  }

  private handleEsc = (e: KeyboardEvent) => {
    if (e.key === "Escape") {
      this.clear();
    }
  };

  private scheduleRender = () => {
    if (this.rafId !== null) return;
    this.rafId = requestAnimationFrame(() => {
      this.rafId = null;
      this.renderFrame();
    });
  };

  private renderFrame() {
    const layer = this.ensureContainer();
    layer.textContent = "";

    for (const target of this.activeTargets) {
      const el = document.querySelector(`[data-nolan-id="${CSS.escape(target.nolanId)}"]`);
      if (!el) continue;
      const rect = el.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) continue;

      const box = document.createElement("div");
      Object.assign(box.style, {
        position: "fixed",
        left: `${Math.max(0, rect.left - 3)}px`,
        top: `${Math.max(0, rect.top - 3)}px`,
        width: `${rect.width + 6}px`,
        height: `${rect.height + 6}px`,
        border: "2px solid #FF9500",
        borderRadius: "8px",
        background: "rgba(255, 174, 0, 0.10)",
        boxShadow: "0 0 18px rgba(255, 149, 0, 0.45), inset 0 0 8px rgba(255, 242, 204, 0.25)",
        pointerEvents: "none",
      });

      if (target.label) {
        const chip = document.createElement("span");
        chip.textContent = `${target.nolanId} · ${target.label}`;
        Object.assign(chip.style, {
          position: "absolute",
          top: "-22px",
          left: "0",
          padding: "2px 8px",
          borderRadius: "6px",
          background: "#141821",
          border: "1px solid #FFAE00",
          color: "#FFF2CC",
          fontSize: "11px",
          fontFamily: "ui-monospace, SFMono-Regular, monospace",
          whiteSpace: "nowrap",
        });
        box.appendChild(chip);
      }

      layer.appendChild(box);
    }
  }

  clear(): void {
    this.activeTargets = [];
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    if (this.container) {
      this.container.remove();
      this.container = null;
    }
    if (this.keyListenerBound) {
      this.keyListenerBound = false;
      window.removeEventListener("keydown", this.handleEsc);
      window.removeEventListener("scroll", this.scheduleRender, true);
      window.removeEventListener("resize", this.scheduleRender);
    }
  }
}

export const nolanHighlighter = new NolanHighlighter();
