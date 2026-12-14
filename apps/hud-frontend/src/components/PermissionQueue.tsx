"use client";

import React, { useState } from "react";
import { useJarvisHudStore, PermissionGate } from "@/store/hudStore";
import { ShieldAlert, Check, X, KeyRound, AlertTriangle, FileCode } from "lucide-react";
import { CodeDiffViewer } from "./CodeDiffViewer";

export function PermissionQueue() {
  const { pendingGates, resolveGate } = useJarvisHudStore();
  const [passkeyInput, setPasskeyInput] = useState<Record<string, string>>({});
  const [inspectingDiffGateId, setInspectingDiffGateId] = useState<string | null>(null);

  if (pendingGates.length === 0) {
    return (
      <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
        <div className="flex items-center gap-2 pb-3 border-b border-jarvis-border/40 mb-3">
          <ShieldAlert className="w-4 h-4 text-emerald-400" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            Permission & Guardrail Gate
          </span>
        </div>
        <div className="py-4 text-center text-xs font-mono text-emerald-400/80 bg-emerald-500/5 rounded-lg border border-emerald-500/20">
          ✓ All guardrails clear. No pending Tier-2 or Tier-3 action gates.
        </div>
      </div>
    );
  }

  return (
    <div className="bg-jarvis-panel/70 border border-amber-500/40 rounded-xl p-4 backdrop-blur-md shadow-[0_0_15px_rgba(245,158,11,0.15)]">
      <div className="flex items-center justify-between pb-3 border-b border-amber-500/30 mb-3">
        <div className="flex items-center gap-2 text-amber-400">
          <AlertTriangle className="w-4 h-4" />
          <span className="font-mono text-xs uppercase tracking-wider font-semibold">
            Action Authorization Required ({pendingGates.length})
          </span>
        </div>
        <span className="text-[10px] font-mono bg-amber-500/20 text-amber-300 px-2 py-0.5 rounded border border-amber-500/30">
          TIER-2 / TIER-3 GATE
        </span>
      </div>

      <div className="space-y-3">
        {pendingGates.map((gate) => (
          <div
            key={gate.gate_id}
            className={`p-3 rounded-lg border ${
              gate.tier === 3
                ? "bg-jarvis-tier3/10 border-jarvis-tier3/60"
                : "bg-amber-500/10 border-amber-500/40"
            }`}
          >
            <div className="flex items-center justify-between mb-1.5">
              <span className="font-mono text-xs font-semibold text-neutral-100">
                {gate.tool_name}
              </span>
              <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-jarvis-surface text-amber-300 border border-amber-500/30">
                {gate.mcp_server}
              </span>
            </div>

            <p className="text-xs text-neutral-300 mb-2 leading-relaxed">
              {gate.explanation}
            </p>

            <div className="mb-2">
              <button
                type="button"
                onClick={() =>
                  setInspectingDiffGateId(
                    inspectingDiffGateId === gate.gate_id ? null : gate.gate_id
                  )
                }
                className="text-[10px] font-mono text-jarvis-cyan hover:underline flex items-center gap-1"
              >
                <FileCode className="w-3 h-3" />
                <span>
                  {inspectingDiffGateId === gate.gate_id
                    ? "Hide Diff Preview"
                    : "Inspect Proposed Code Diff"}
                </span>
              </button>
            </div>

            {inspectingDiffGateId === gate.gate_id && (
              <div className="mb-3">
                <CodeDiffViewer
                  diffText={
                    `--- a/src/telemetry/hook.ts\n+++ b/src/telemetry/hook.ts\n@@ -12,4 +12,8 @@\n export function useTelemetry() {\n-  return { status: 'idle' };\n+  const [connected, setConnected] = useState(false);\n+  useEffect(() => {\n+    // Auto-reconnect WebSocket bridge\n+  }, []);\n+  return { status: 'streaming', connected };\n }`
                  }
                  fileName={gate.tool_name}
                  onClose={() => setInspectingDiffGateId(null)}
                />
              </div>
            )}

            {gate.tier === 3 && (
              <div className="flex items-center gap-2 mb-2">
                <KeyRound className="w-3.5 h-3.5 text-jarvis-tier3" />
                <input
                  type="password"
                  placeholder="Enter 2FA master passkey..."
                  value={passkeyInput[gate.gate_id] || ""}
                  onChange={(e) =>
                    setPasskeyInput({ ...passkeyInput, [gate.gate_id]: e.target.value })
                  }
                  className="bg-jarvis-canvas/90 border border-jarvis-border rounded px-2 py-1 text-xs text-neutral-100 font-mono focus:outline-none focus:border-jarvis-tier3 flex-1"
                />
              </div>
            )}

            <div className="flex items-center justify-end gap-2 pt-1 border-t border-jarvis-border/40">
              <button
                onClick={() => {
                  void resolveGate(gate.gate_id, "DENIED").catch((err) =>
                    console.error("Failed to deny gate:", err)
                  );
                }}
                className="px-3 py-1.5 rounded bg-jarvis-card hover:bg-jarvis-border text-xs font-mono text-neutral-300 border border-jarvis-border flex items-center gap-1 transition-colors"
              >
                <X className="w-3 h-3 text-red-400" />
                <span>Abort</span>
              </button>

              <button
                onClick={() => {
                  void resolveGate(gate.gate_id, "APPROVED", passkeyInput[gate.gate_id]).catch((err) =>
                    console.error("Failed to approve gate:", err)
                  );
                }}
                className="px-3 py-1.5 rounded bg-amber-500/20 hover:bg-amber-500/30 text-xs font-mono text-amber-300 border border-amber-500/50 flex items-center gap-1 transition-colors"
              >
                <Check className="w-3 h-3" />
                <span>Authorize & Proceed</span>
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
