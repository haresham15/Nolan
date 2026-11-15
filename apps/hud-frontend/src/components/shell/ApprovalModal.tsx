"use client";

import React, { useState } from "react";
import { useJarvisHudStore, PermissionGate } from "@/store/hudStore";
import { ShieldAlert, X, Check, Ban, Lock, AlertTriangle, KeyRound } from "lucide-react";

export function ApprovalModal() {
  const { approvalModalGate, setApprovalModalGate, resolveGate } = useJarvisHudStore();
  const [passkey, setPasskey] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  if (!approvalModalGate) return null;

  const isTier3 = approvalModalGate.tier === 3;

  const handleApprove = async () => {
    if (isTier3 && !passkey.trim()) {
      setErrorMsg("Tier-3 Critical action requires a hardware passkey confirmation.");
      return;
    }
    setIsSubmitting(true);
    setErrorMsg(null);
    try {
      await resolveGate(approvalModalGate.gate_id, "APPROVED", passkey || undefined);
      setApprovalModalGate(null);
    } catch (e) {
      setErrorMsg("Failed to approve action: " + String(e));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDeny = async () => {
    setIsSubmitting(true);
    try {
      await resolveGate(approvalModalGate.gate_id, "DENIED");
      setApprovalModalGate(null);
    } catch (e) {
      setErrorMsg("Failed to deny action: " + String(e));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="approval-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-md animate-in fade-in duration-200"
    >
      <div className="relative w-full max-w-xl bg-jarvis-panel border border-amber-500/50 rounded-2xl shadow-2xl overflow-hidden font-sans">
        {/* Header Bar */}
        <div className="flex items-center justify-between px-5 py-3.5 bg-amber-500/10 border-b border-amber-500/30">
          <div className="flex items-center gap-2.5">
            <ShieldAlert className="w-5 h-5 text-amber-400" />
            <h3 id="approval-title" className="font-sans font-bold text-sm text-neutral-100">
              Permission Gate Required — Tier {approvalModalGate.tier}
            </h3>
          </div>
          <button
            onClick={() => setApprovalModalGate(null)}
            className="p-1 rounded-md hover:bg-jarvis-surface text-neutral-400 hover:text-neutral-200"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content Body */}
        <div className="p-5 space-y-4 text-xs font-mono">
          <div className="p-3 rounded-lg bg-jarvis-surface/80 border border-jarvis-border/60 space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-neutral-400">Target Server:</span>
              <span className="text-jarvis-cyan font-bold">{approvalModalGate.mcp_server}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-neutral-400">Tool Operation:</span>
              <span className="text-neutral-200 font-bold">{approvalModalGate.tool_name}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-neutral-400">Created:</span>
              <span className="text-neutral-400">
                {new Date(approvalModalGate.created_at).toLocaleTimeString()}
              </span>
            </div>
          </div>

          <div>
            <span className="text-[11px] font-semibold text-neutral-400 uppercase tracking-wider">
              Reason & Impact
            </span>
            <p className="mt-1 text-neutral-200 font-sans text-sm leading-relaxed p-3 rounded-lg bg-jarvis-surface/60 border border-jarvis-border/50">
              {approvalModalGate.explanation}
            </p>
          </div>

          <div>
            <span className="text-[11px] font-semibold text-neutral-400 uppercase tracking-wider">
              Payload Preview
            </span>
            <pre className="mt-1 p-3 rounded-lg bg-jarvis-canvas border border-jarvis-border/60 text-neutral-300 text-[11px] overflow-x-auto max-h-40">
              {JSON.stringify(approvalModalGate.payload_preview, null, 2)}
            </pre>
          </div>

          {/* Tier-3 Passkey Confirmation */}
          {isTier3 && (
            <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 space-y-2">
              <div className="flex items-center gap-2 text-red-400 font-bold text-xs">
                <Lock className="w-4 h-4" />
                <span>Tier-3 Critical Protection: Hardware Confirmation</span>
              </div>
              <p className="text-[11px] font-sans text-neutral-300">
                Enter your administrative passkey or touch your security key to authorize this action.
              </p>
              <div className="flex items-center gap-2">
                <KeyRound className="w-4 h-4 text-neutral-400" />
                <input
                  type="password"
                  value={passkey}
                  onChange={(e) => setPasskey(e.target.value)}
                  placeholder="Enter administrative passkey..."
                  className="flex-1 bg-jarvis-canvas border border-jarvis-border rounded px-3 py-1.5 text-xs text-neutral-200 focus:outline-none focus:border-red-400"
                />
              </div>
            </div>
          )}

          {errorMsg && (
            <div className="p-2.5 rounded bg-red-500/15 border border-red-500/30 text-red-400 text-xs font-sans">
              {errorMsg}
            </div>
          )}
        </div>

        {/* Footer Actions */}
        <div className="flex items-center justify-end gap-3 px-5 py-3.5 bg-jarvis-surface/90 border-t border-jarvis-border/70">
          <button
            onClick={handleDeny}
            disabled={isSubmitting}
            className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-jarvis-panel hover:bg-jarvis-card text-neutral-300 hover:text-neutral-100 border border-jarvis-border text-xs font-sans font-medium transition-colors"
          >
            <Ban className="w-3.5 h-3.5 text-red-400" />
            <span>Deny action</span>
          </button>
          <button
            onClick={handleApprove}
            disabled={isSubmitting}
            className={`flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-sans font-semibold transition-all ${
              isTier3
                ? "bg-red-500 hover:bg-red-400 text-neutral-950"
                : "bg-amber-400 hover:bg-amber-300 text-neutral-950 shadow-[0_0_12px_rgba(251,191,36,0.3)]"
            }`}
          >
            <Check className="w-3.5 h-3.5" />
            <span>{isTier3 ? "Authorize critical action" : "Approve action"}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
