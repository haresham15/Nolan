"use client";

import React, { useEffect, useRef, useState } from "react";
import { shouldContextDrawerOpen, useNolanHudStore } from "@/store/hudStore";
import {
  AlertOctagon,
  Ban,
  Check,
  ExternalLink,
  Hand,
  KeyRound,
  Monitor,
  Pin,
  PinOff,
  ShieldAlert,
  Waypoints,
  X,
} from "lucide-react";

export interface ContextDrawerPinTransition {
  manualPin: boolean;
  inspectorOpen: boolean;
}

/**
 * Computes the next pin and open state when toggling the Contextual Action Drawer pin button.
 * Unpinning while the contextual queue is already empty immediately collapses the drawer.
 */
export function toggleContextDrawerPin(params: {
  manualPin: boolean;
  hasActiveContext: boolean;
  inspectorOpen: boolean;
}): ContextDrawerPinTransition {
  const nextPin = !params.manualPin;
  if (!nextPin && !params.hasActiveContext) {
    return { manualPin: false, inspectorOpen: false };
  }
  return { manualPin: nextPin, inspectorOpen: params.inspectorOpen };
}

export function ContextualActionDrawer() {
  const inspectorOpen = useNolanHudStore((s) => s.inspectorOpen);
  const setInspectorOpen = useNolanHudStore((s) => s.setInspectorOpen);
  const pendingGates = useNolanHudStore((s) => s.pendingGates);
  const resolveGate = useNolanHudStore((s) => s.resolveGate);
  const setApprovalModalGate = useNolanHudStore((s) => s.setApprovalModalGate);
  const computerUseState = useNolanHudStore((s) => s.computerUseState);
  const takeOverComputerUse = useNolanHudStore((s) => s.takeOverComputerUse);
  const emergencyAbort = useNolanHudStore((s) => s.emergencyAbort);
  const a2aEscalations = useNolanHudStore((s) => s.a2aEscalations);
  const setActiveWorkspace = useNolanHudStore((s) => s.setActiveWorkspace);

  const [manualPin, setManualPin] = useState(false);
  const [resolvingGateId, setResolvingGateId] = useState<string | null>(null);
  const [takingOver, setTakingOver] = useState(false);
  const [drawerError, setDrawerError] = useState<string | null>(null);

  const hasActiveContext = shouldContextDrawerOpen({
    pendingGates,
    computerUseActive: computerUseState.active,
    escalations: a2aEscalations,
  });

  const prevHasActiveRef = useRef<boolean>(false);
  const prevInspectorOpenRef = useRef<boolean>(inspectorOpen);

  // Auto-open when contextual items arrive; auto-collapse when queue empties unless manually pinned.
  useEffect(() => {
    const wasActive = prevHasActiveRef.current;
    const wasInspectorOpen = prevInspectorOpenRef.current;

    if (!wasActive && hasActiveContext) {
      if (!inspectorOpen) {
        setInspectorOpen(true);
      }
    } else if (wasActive && !hasActiveContext) {
      if (inspectorOpen && !manualPin) {
        setInspectorOpen(false);
      }
    } else if (!hasActiveContext && !wasInspectorOpen && inspectorOpen) {
      setManualPin(true);
    } else if (wasInspectorOpen && !inspectorOpen && manualPin) {
      setManualPin(false);
    }

    prevHasActiveRef.current = hasActiveContext;
    prevInspectorOpenRef.current = inspectorOpen;
  }, [hasActiveContext, inspectorOpen, manualPin, setInspectorOpen]);

  // Ctrl+I / Cmd+I toggles the drawer manually
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "i") {
        e.preventDefault();
        const nextOpen = !inspectorOpen;
        if (!nextOpen) {
          setManualPin(false);
        } else if (!hasActiveContext) {
          setManualPin(true);
        }
        setInspectorOpen(nextOpen);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    const handleTogglePin = () => {
    const next = toggleContextDrawerPin({
      manualPin,
      hasActiveContext,
      inspectorOpen,
    });
    setManualPin(next.manualPin);
    if (next.inspectorOpen !== inspectorOpen) {
      setInspectorOpen(next.inspectorOpen);
    }
  };

  return () => window.removeEventListener("keydown", handleKeyDown);
  }, [inspectorOpen, hasActiveContext, setInspectorOpen]);

  if (!inspectorOpen) return null;

  const activeItemCount =
    pendingGates.length + (computerUseState.active ? 1 : 0) + a2aEscalations.length;

  const handleResolveGate = async (gateId: string, resolution: "APPROVED" | "DENIED") => {
    setResolvingGateId(gateId);
    setDrawerError(null);
    try {
      await resolveGate(gateId, resolution);
    } catch (err) {
      setDrawerError(`Gate resolution failed: ${String(err)}`);
    } finally {
      setResolvingGateId(null);
    }
  };

  const handleTakeOver = async () => {
    setTakingOver(true);
    setDrawerError(null);
    try {
      const res = await takeOverComputerUse();
      if (res && res.success === false) {
        setDrawerError(res.error || "Unable to release autonomous OS control.");
      }
    } finally {
      setTakingOver(false);
    }
  };

  const handleClose = () => {
    setManualPin(false);
    setInspectorOpen(false);
  };

  const handleTogglePin = () => {
    const next = toggleContextDrawerPin({
      manualPin,
      hasActiveContext,
      inspectorOpen,
    });
    setManualPin(next.manualPin);
    if (next.inspectorOpen !== inspectorOpen) {
      setInspectorOpen(next.inspectorOpen);
    }
  };

  return (
    <aside
      aria-label="Contextual action drawer"
      className="w-80 2xl:w-96 nolan-glass-panel border-l border-white/15 flex flex-col h-full select-none shrink-0 z-20"
    >
      {/* Header */}
      <div className="h-14 px-4 border-b border-white/10 flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <span
            aria-hidden="true"
            className={`w-2 h-2 rounded-full shrink-0 ${
              hasActiveContext ? "bg-[#FF4D1C]" : "bg-[#00E5FF]"
            }`}
          />
          <h2 className="font-sans font-semibold text-sm text-[#F4F7FB] truncate">
            Contextual Actions
          </h2>
          {activeItemCount > 0 && (
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#121721] border border-white/10 text-[#00E5FF]">
              {activeItemCount}
            </span>
          )}
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={handleTogglePin}
            aria-pressed={manualPin}
            title={manualPin ? "Unpin (auto-hide when queue empties)" : "Pin drawer open"}
            aria-label={manualPin ? "Unpin drawer" : "Pin drawer open"}
            className={`p-1.5 rounded-md border transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${
              manualPin
                ? "bg-[#2563EB]/20 border-[#00E5FF]/45 text-[#00E5FF]"
                : "border-transparent text-[#8492A6] hover:text-[#F4F7FB] hover:bg-white/[0.05]"
            }`}
          >
            {manualPin ? (
              <Pin className="w-3.5 h-3.5" aria-hidden="true" />
            ) : (
              <PinOff className="w-3.5 h-3.5" aria-hidden="true" />
            )}
          </button>

          <button
            type="button"
            onClick={handleClose}
            className="p-1.5 rounded-md border border-transparent text-[#8492A6] hover:text-[#F4F7FB] hover:bg-white/[0.05] transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF]"
            aria-label="Close contextual drawer (Ctrl+I)"
            title="Close Drawer (Ctrl+I)"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Scrollable Body */}
      <div className="flex-1 overflow-y-auto p-3.5 space-y-3 font-sans text-xs">
        {drawerError && (
          <div className="p-2.5 rounded-lg border border-[#FF4D1C]/50 bg-[#FF4D1C]/15 text-[#FF4D1C] font-mono text-[11px]">
            {drawerError}
          </div>
        )}

        {/* 1. Ghost Desktop PiP (Computer Use) */}
        {computerUseState.active && (
          <section
            aria-label="Live Ghost Desktop PiP"
            className="rounded-lg bg-[#0D1117]/95 border border-[#FF4D1C]/60 p-3 space-y-2.5"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <Monitor className="w-4 h-4 text-[#FF4D1C] shrink-0" aria-hidden="true" />
                <div className="min-w-0">
                  <div className="font-mono text-[11px] font-semibold text-[#FF4D1C] uppercase tracking-wider">
                    Ghost Desktop PiP
                  </div>
                  <p className="font-mono text-[10px] text-[#8492A6] truncate">
                    Desktop #{computerUseState.targetDesktop} · {computerUseState.fps || 2} fps ·{" "}
                    {computerUseState.mode}
                  </p>
                </div>
              </div>
              <span className="text-[10px] font-mono text-[#FF4D1C] font-semibold shrink-0">
                LIVE
              </span>
            </div>

            <div className="rounded-md bg-[#06080C] border border-white/10 overflow-hidden aspect-video flex items-center justify-center">
              {computerUseState.latestFrameB64 ? (
                <img
                  src={`data:image/png;base64,${computerUseState.latestFrameB64}`}
                  alt={`Ghost Desktop ${computerUseState.targetDesktop} live stream`}
                  className="w-full h-full object-contain"
                />
              ) : (
                <p className="px-3 text-center text-[11px] font-mono text-[#8492A6]">
                  Awaiting 2 fps Ghost Desktop frame...
                </p>
              )}
            </div>

            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => void handleTakeOver()}
                disabled={takingOver}
                className="flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded bg-[#2563EB] hover:bg-[#2563EB]/90 text-[#F4F7FB] font-mono text-[11px] font-semibold transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] disabled:opacity-60"
              >
                <Hand className="w-3.5 h-3.5" aria-hidden="true" />
                <span>{takingOver ? "Releasing..." : "Take Over"}</span>
              </button>

              <button
                type="button"
                onClick={() => void emergencyAbort()}
                className="flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded bg-[#FF4D1C] hover:bg-[#FF4D1C]/90 text-[#06080C] font-mono text-[11px] font-bold transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#FF4D1C]"
              >
                <AlertOctagon className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Abort (F12)</span>
              </button>
            </div>
          </section>
        )}

        {/* 2. Tier-2 / Pending Approval Gates */}
        {pendingGates.length > 0 && (
          <section aria-label="Pending approval gates" className="space-y-2.5">
            <div className="text-[10px] font-mono uppercase tracking-wider text-[#8492A6]">
              Pending Authorization ({pendingGates.length})
            </div>

            {pendingGates.map((gate) => {
              const isTier3 = gate.tier >= 3;
              const isBusy = resolvingGateId === gate.gate_id;

              const handleTogglePin = () => {
    const next = toggleContextDrawerPin({
      manualPin,
      hasActiveContext,
      inspectorOpen,
    });
    setManualPin(next.manualPin);
    if (next.inspectorOpen !== inspectorOpen) {
      setInspectorOpen(next.inspectorOpen);
    }
  };

  return (
                <div
                  key={gate.gate_id}
                  className={`rounded-lg p-3 bg-[#0D1117]/95 border space-y-2 ${
                    isTier3 ? "border-[#FF4D1C]/60" : "border-[#FF4D1C]/45"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 min-w-0">
                      <ShieldAlert
                        className="w-3.5 h-3.5 shrink-0 text-[#FF4D1C]"
                        aria-hidden="true"
                      />
                      <span className="font-mono text-[11px] font-semibold text-[#FF4D1C]">
                        Tier-{gate.tier} Gate
                      </span>
                    </div>
                    <span className="font-mono text-[10px] text-[#00E5FF] truncate">
                      {gate.mcp_server}
                    </span>
                  </div>

                  <div className="font-mono text-[11px] text-[#F4F7FB] font-semibold truncate">
                    {gate.tool_name}
                  </div>

                  <p className="text-xs text-[#E2E8F0] leading-snug">{gate.explanation}</p>

                  {gate.payload_preview && Object.keys(gate.payload_preview).length > 0 && (
                    <pre className="p-2 rounded bg-[#06080C] border border-white/10 font-mono text-[10px] text-[#8492A6] overflow-x-auto max-h-24">
                      {JSON.stringify(gate.payload_preview, null, 2)}
                    </pre>
                  )}

                  <div className="flex items-center gap-2 pt-1">
                    {isTier3 ? (
                      <button
                        type="button"
                        onClick={() => setApprovalModalGate(gate)}
                        className="flex-1 flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded bg-[#FF4D1C] text-[#06080C] font-mono text-[11px] font-bold hover:opacity-90 transition-opacity duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#FF4D1C]"
                      >
                        <KeyRound className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>Passkey Gate</span>
                      </button>
                    ) : (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleResolveGate(gate.gate_id, "APPROVED")}
                        className="flex-1 flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded bg-[#00E5FF] text-[#06080C] font-mono text-[11px] font-bold hover:opacity-90 transition-opacity duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] disabled:opacity-60"
                      >
                        <Check className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>Approve</span>
                      </button>
                    )}

                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => void handleResolveGate(gate.gate_id, "DENIED")}
                      className="flex-1 flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded bg-[#121721] hover:bg-[#FF4D1C]/20 border border-white/15 hover:border-[#FF4D1C]/60 text-[#F4F7FB] font-mono text-[11px] font-semibold transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#FF4D1C] disabled:opacity-60"
                    >
                      <Ban className="w-3.5 h-3.5 text-[#FF4D1C]" aria-hidden="true" />
                      <span>Deny</span>
                    </button>
                  </div>
                </div>
              );
            })}
          </section>
        )}

        {/* 3. Live A2A Escalation Trace */}
        {a2aEscalations.length > 0 && (
          <section aria-label="Live A2A escalations" className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-mono uppercase tracking-wider text-[#8492A6]">
                A2A Escalations ({a2aEscalations.length})
              </span>
              <button
                type="button"
                onClick={() => setActiveWorkspace("fleet", "a2a")}
                className="inline-flex items-center gap-1 text-[10px] font-mono text-[#00E5FF] hover:underline cursor-pointer"
              >
                <span>Open Fleet</span>
                <ExternalLink className="w-3 h-3" aria-hidden="true" />
              </button>
            </div>

            {a2aEscalations.map((esc, idx) => (
              <div
                key={esc.msg_id || `${esc.thread_id || "esc"}-${idx}`}
                className="rounded-lg p-3 bg-[#0D1117]/95 border border-[#FF4D1C]/45 space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2 font-mono text-[11px]">
                  <span className="inline-flex items-center gap-1.5 text-[#FF4D1C] font-semibold truncate">
                    <Waypoints className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                    <span className="truncate">
                      {esc.from_agent || "peer"} → {esc.to_agent || "operator"}
                    </span>
                  </span>
                  {esc.created_at && (
                    <span className="text-[10px] text-[#8492A6] shrink-0">
                      {new Date(esc.created_at).toLocaleTimeString()}
                    </span>
                  )}
                </div>

                <p className="text-xs text-[#F4F7FB] leading-snug">
                  {esc.reason || esc.summary || "Peer agent escalated thread for operator review."}
                </p>

                {esc.thread_id && (
                  <div className="font-mono text-[10px] text-[#8492A6] truncate">
                    Thread: {esc.thread_id}
                  </div>
                )}
              </div>
            ))}
          </section>
        )}

        {/* 4. Empty State (Only visible when manually pinned open) */}
        {!hasActiveContext && (
          <div className="rounded-lg bg-[#0D1117]/80 border border-white/10 p-4 text-center space-y-2">
            <p className="text-xs text-[#F4F7FB] font-medium">Action queue clear</p>
            <p className="text-[11px] font-mono text-[#8492A6] leading-relaxed">
              Tier-2 gates, live 2 fps Ghost Desktop PiP, and A2A escalations appear here
              automatically when active.
            </p>
            {manualPin && (
              <button
                type="button"
                onClick={handleClose}
                className="px-3 py-1 rounded bg-[#121721] hover:bg-white/[0.06] border border-white/10 text-[11px] font-mono text-[#8492A6] hover:text-[#F4F7FB] cursor-pointer"
              >
                Unpin &amp; Collapse
              </button>
            )}
          </div>
        )}
      </div>
    </aside>
  );
}
