"use client";

import React, { useId, useRef, useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import {
  Activity,
  Bell,
  Check,
  Clock,
  Gauge,
  PauseCircle,
  PhoneCall,
  PhoneOutgoing,
  Play,
  Plus,
  Radio,
  RefreshCw,
  ShieldCheck,
  Trash2,
  UserCheck,
  UserX,
  Webhook,
  X,
} from "lucide-react";
import { HookRuleItem, useJarvisHudStore } from "@/store/hudStore";

export function AutonomyView() {
  const {
    presence,
    autonomyPaused,
    hooks,
    hookRuns,
    watchers,
    notifications,
    voiceCalls,
    activeCall,
    tokenBudget,
    toggleAutonomyPause,
    setPresenceMode,
    createHook,
    toggleHook,
    triggerHook,
    deleteHook,
    ackNotification,
    triggerVoiceCall,
    pollWatcher,
    fetchAutonomyState,
  } = useJarvisHudStore();

  const shouldReduceMotion = useReducedMotion();
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const dialogTitleId = useId();

  const [callReason, setCallReason] = useState("Live diagnostic briefing from J.A.R.V.I.S. Autonomy Console.");
  const [calling, setCalling] = useState(false);
  const [callFeedback, setCallFeedback] = useState<string | null>(null);

  // Create-Hook Modal Form State
  const [hookName, setHookName] = useState("");
  const [hookDesc, setHookDesc] = useState("");
  const [triggerType, setTriggerType] = useState<HookRuleItem["trigger_type"]>("EVENT");
  const [triggerValue, setTriggerValue] = useState("github.workflow.failed");
  const [actionType, setActionType] = useState<HookRuleItem["action_type"]>("NOTIFY");
  const [protocolId, setProtocolId] = useState("PROTOCOL_01_MORNING_BOOT");
  const [severity, setSeverity] = useState<HookRuleItem["severity"]>("HIGH");
  const [cooldownSec, setCooldownSec] = useState(300);
  const [onlyWhenAway, setOnlyWhenAway] = useState(true);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const handleTriggerTypeChange = (nextType: HookRuleItem["trigger_type"]) => {
    setTriggerType(nextType);
    const defaults: Record<HookRuleItem["trigger_type"], string> = {
      EVENT: "github.workflow.failed",
      CRON: "0 8 * * 1-5",
      INTERVAL: "300",
      WEBHOOK: "custom",
      PRESENCE: "AWAY",
    };
    setTriggerValue(defaults[nextType]);
  };

  const openCreateModal = () => {
    dialogRef.current?.showModal();
  };

  const closeCreateModal = () => {
    if (dialogRef.current) {
      dialogRef.current.close();
      dialogRef.current.returnValue = "";
    }
  };

  const handleCreateHook = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!hookName.trim()) return;
    const trigger_config =
      triggerType === "CRON"
        ? { cron: triggerValue || "0 8 * * 1-5" }
        : triggerType === "INTERVAL"
          ? { interval_sec: Number(triggerValue) || 300 }
          : triggerType === "PRESENCE"
            ? { target_state: triggerValue || "AWAY" }
            : { topic: triggerValue || "webhook.custom" };

    const action_config =
      actionType === "CALL_USER"
        ? { reason_template: hookDesc || hookName }
        : actionType === "DAG_COMMAND"
          ? { prompt_template: hookDesc || hookName }
          : actionType === "PROTOCOL"
            ? { protocol_id: protocolId }
            : { title: hookName, message_template: hookDesc || "Autonomous hook triggered." };

    const ok = await createHook({
      name: hookName.trim(),
      description: hookDesc.trim(),
      enabled: true,
      trigger_type: triggerType,
      trigger_config,
      action_type: actionType,
      action_config,
      severity,
      cooldown_sec: cooldownSec,
      only_when_away: onlyWhenAway,
      max_tier: 1,
    });
    if (ok) {
      setHookName("");
      setHookDesc("");
      closeCreateModal();
    }
  };

  const handleTestCall = async () => {
    setCalling(true);
    setCallFeedback(null);
    try {
      const res = await triggerVoiceCall(callReason);
      if (res?.simulated) {
        setCallFeedback("Simulated call logged (set TWILIO_* & JARVIS_PUBLIC_URL in DPAPI vault for live PSTN).");
      } else if (res?.success) {
        setCallFeedback(`Outbound Twilio + Gemini 3.8 Live call ringing (${res.call_id}).`);
      } else {
        setCallFeedback(res?.error || "Unable to initiate outbound call.");
      }
    } catch (err) {
      setCallFeedback(`Call request failed: ${String(err)}`);
    } finally {
      setCalling(false);
    }
  };

  const budgetPct = Math.min(
    100,
    Math.round((tokenBudget.hourly_tokens_used / Math.max(1, tokenBudget.hourly_token_limit)) * 100)
  );

  const entranceTransition = shouldReduceMotion
    ? { duration: 0 }
    : { duration: 0.35, ease: [0.16, 1, 0.3, 1] as const };

  return (
    <motion.div
      initial={shouldReduceMotion ? false : { opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={entranceTransition}
      className="space-y-6 max-w-6xl mx-auto pb-16 font-sans"
    >
      {/* 1. Header Strip: Presence, Global Autonomy Switch & Hydrogen Usage Budget */}
      <section className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-jarvis-border/70">
        <div>
          <div className="flex items-center gap-2.5">
            <Radio className="w-5 h-5 text-jarvis-cyan" aria-hidden="true" />
            <h1 className="text-xl font-semibold tracking-tight text-neutral-100">
              Autonomy, Hooks &amp; Voice Escalation
            </h1>
            <span
              className={`px-2 py-0.5 rounded text-[11px] font-mono uppercase tracking-wider border ${
                presence.is_away
                  ? "bg-amber-500/15 text-amber-300 border-amber-500/40"
                  : "bg-emerald-500/15 text-emerald-300 border-emerald-500/40"
              }`}
            >
              {presence.state}
            </span>
          </div>
          <p className="text-sm text-neutral-400 mt-1">
            Event-driven hooks, background watchers, Hydrogen token budgets, and live Twilio + Gemini 3.8 phone calls.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Presence Override Pills */}
          <div className="inline-flex rounded-lg bg-jarvis-surface border border-jarvis-border/80 p-1 text-xs font-mono">
            {(["AUTO", "AT_DESK", "AWAY", "DND_SLEEP"] as const).map((mode) => {
              const active =
                (mode === "AUTO" && !presence.manual_override) ||
                presence.manual_override === mode;
              return (
                <button
                  key={mode}
                  type="button"
                  onClick={() => setPresenceMode(mode)}
                  className={`px-2.5 py-1 rounded-md transition-colors ${
                    active
                      ? "bg-jarvis-cyan text-neutral-950 font-semibold"
                      : "text-neutral-400 hover:text-neutral-100"
                  }`}
                >
                  {mode === "AT_DESK" ? "DESK" : mode === "DND_SLEEP" ? "DND" : mode}
                </button>
              );
            })}
          </div>

          <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-jarvis-panel border border-jarvis-border/80 text-xs font-mono text-neutral-200 cursor-pointer">
            <PauseCircle className="w-3.5 h-3.5 text-amber-400" aria-hidden="true" />
            <span>Pause Hooks</span>
            <input
              type="checkbox"
              {...({ switch: "" } as Record<string, string>)}
              checked={autonomyPaused}
              onChange={(e) => toggleAutonomyPause(e.target.checked)}
              aria-label="Pause all autonomous hooks"
            />
          </label>

          <button
            type="button"
            onClick={() => fetchAutonomyState()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-jarvis-panel border border-jarvis-border/80 text-xs font-mono text-neutral-300 hover:text-neutral-100 hover:border-jarvis-cyan/60 transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            Sync
          </button>
        </div>
      </section>

      {/* 2. Active Live Call Banner (when ringing or live) */}
      {activeCall && (
        <section
          aria-live="polite"
          className="p-4 rounded-xl bg-jarvis-panel border border-jarvis-cyan/70 space-y-3"
        >
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <PhoneCall className="w-4 h-4 text-jarvis-cyan animate-pulse" aria-hidden="true" />
              <span className="font-mono text-xs uppercase tracking-wider text-jarvis-cyan">
                Live Voice Session · {activeCall.direction} · {activeCall.status}
              </span>
            </div>
            <span className="text-xs font-mono text-neutral-400">{activeCall.id}</span>
          </div>
          <p className="text-sm text-neutral-200">{activeCall.reason}</p>
          {activeCall.transcript.length > 0 && (
            <div className="max-h-40 overflow-y-auto space-y-1.5 pt-2 border-t border-jarvis-border/60 font-mono text-xs">
              {activeCall.transcript.map((line, i) => (
                <div key={i} className="flex gap-2">
                  <span className={line.role === "JARVIS" ? "text-jarvis-cyan font-semibold" : "text-amber-300 font-semibold"}>
                    {line.role}:
                  </span>
                  <span className="text-neutral-200">{line.text}</span>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* 3. Operational Telemetry Grid: Hydrogen Budget + Live Outbound Call Trigger */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Hydrogen Token Savings & Budget Gauge */}
        <div className="lg:col-span-5 p-5 rounded-xl bg-jarvis-panel border border-jarvis-border/80 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Gauge className="w-4 h-4 text-jarvis-cyan" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-neutral-100">Hydrogen Usage &amp; Savings</h2>
            </div>
            <span
              className={`text-[11px] font-mono px-2 py-0.5 rounded ${
                tokenBudget.degraded_mode
                  ? "bg-amber-500/20 text-amber-300"
                  : "bg-emerald-500/15 text-emerald-300"
              }`}
            >
              {tokenBudget.degraded_mode ? "BUDGET DEGRADED" : "OPTIMAL"}
            </span>
          </div>

          <div className="space-y-1.5">
            <div className="flex justify-between text-xs font-mono text-neutral-400">
              <span>Hourly Autonomous Spend</span>
              <span className="text-neutral-200">
                {tokenBudget.hourly_tokens_used.toLocaleString()} / {tokenBudget.hourly_token_limit.toLocaleString()} tok
              </span>
            </div>
            <div className="h-2 w-full rounded-full bg-jarvis-surface overflow-hidden">
              <div
                className="h-full bg-jarvis-cyan transition-[width] duration-300"
                style={{ width: `${budgetPct}%` }}
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3 pt-1 text-center">
            <div className="p-2.5 rounded-lg bg-jarvis-surface/80 border border-jarvis-border/50">
              <div className="text-base font-mono font-semibold text-jarvis-cyan">
                {tokenBudget.cache_hits_today}
              </div>
              <div className="text-[11px] text-neutral-400">0-Tok Hits</div>
            </div>
            <div className="p-2.5 rounded-lg bg-jarvis-surface/80 border border-jarvis-border/50">
              <div className="text-base font-mono font-semibold text-emerald-300">
                {tokenBudget.tokens_saved_estimate.toLocaleString()}
              </div>
              <div className="text-[11px] text-neutral-400">Tokens Saved</div>
            </div>
            <div className="p-2.5 rounded-lg bg-jarvis-surface/80 border border-jarvis-border/50">
              <div className="text-base font-mono font-semibold text-amber-300">
                {tokenBudget.hourly_calls_placed}/{tokenBudget.hourly_call_limit}
              </div>
              <div className="text-[11px] text-neutral-400">Calls / Hr</div>
            </div>
          </div>
        </div>

        {/* Outbound Voice Call Bridge (Twilio Media Streams <-> Gemini 3.8 Live) */}
        <div className="lg:col-span-7 p-5 rounded-xl bg-jarvis-panel border border-jarvis-border/80 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <PhoneOutgoing className="w-4 h-4 text-jarvis-cyan" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-neutral-100">
                Twilio Voice &harr; Gemini 3.8 Live Bridge
              </h2>
            </div>
            <span className="text-[11px] font-mono text-neutral-400">
              Barge-in + NON_BLOCKING Tools
            </span>
          </div>

          <div className="flex flex-col sm:flex-row gap-2.5">
            <input
              type="text"
              value={callReason}
              onChange={(e) => setCallReason(e.target.value)}
              placeholder="Reason for J.A.R.V.I.S. to call your phone..."
              aria-label="Outbound call briefing reason"
              className="flex-1 px-3 py-2 rounded-lg bg-jarvis-surface border border-jarvis-border text-sm text-neutral-100 placeholder:text-neutral-500 focus:outline-none focus:border-jarvis-cyan"
            />
            <button
              type="button"
              disabled={calling}
              onClick={handleTestCall}
              className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-jarvis-cyan text-neutral-950 font-semibold text-sm hover:opacity-90 disabled:opacity-50 transition-opacity shrink-0"
            >
              <PhoneCall className="w-4 h-4" aria-hidden="true" />
              {calling ? "Dialing..." : "Call Me Now"}
            </button>
          </div>

          {callFeedback && (
            <p className="text-xs font-mono text-jarvis-cyan" role="status">
              {callFeedback}
            </p>
          )}

          {/* Watchers Health Strip */}
          <div className="pt-2 border-t border-jarvis-border/60">
            <div className="text-[11px] font-mono uppercase tracking-wider text-neutral-500 mb-2">
              Background Watchers
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              {watchers.map((w) => (
                <button
                  key={w.name}
                  type="button"
                  onClick={() => pollWatcher(w.name)}
                  title="Click to force immediate poll"
                  className="text-left p-2 rounded-lg bg-jarvis-surface/70 border border-jarvis-border/60 hover:border-jarvis-cyan/60 transition-colors"
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="text-xs font-mono text-neutral-200 truncate">{w.name}</span>
                    <span
                      className={`w-2 h-2 rounded-full shrink-0 ${
                        w.status === "RUNNING"
                          ? "bg-emerald-400"
                          : w.status === "DEGRADED"
                            ? "bg-amber-400"
                            : "bg-neutral-500"
                      }`}
                    />
                  </div>
                  <div className="text-[10px] font-mono text-neutral-500 mt-1">
                    {w.events_emitted} events · {w.error_count} err
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* 4. Autonomous Hooks Registry */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Webhook className="w-4 h-4 text-jarvis-cyan" aria-hidden="true" />
            <h2 className="text-base font-semibold text-neutral-100">
              Autonomous Hooks ({hooks.filter((h) => h.enabled).length} active / {hooks.length} total)
            </h2>
          </div>
          <button
            type="button"
            onClick={openCreateModal}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-jarvis-panel border border-jarvis-cyan/60 text-xs font-mono text-jarvis-cyan hover:bg-jarvis-cyan/10 transition-colors"
          >
            <Plus className="w-3.5 h-3.5" aria-hidden="true" />
            New Hook
          </button>
        </div>

        <div className="divide-y divide-jarvis-border/60 rounded-xl bg-jarvis-panel border border-jarvis-border/80 overflow-hidden">
          {hooks.length === 0 ? (
            <div className="p-6 text-sm text-neutral-400 text-center">
              No autonomous hooks loaded yet. Ensure the daemon is running on port 8420.
            </div>
          ) : (
            hooks.map((hook) => (
              <div
                key={hook.id}
                className="p-4 flex flex-col md:flex-row md:items-center justify-between gap-3 hover:bg-jarvis-surface/40 transition-colors"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-neutral-100">{hook.name}</span>
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-jarvis-surface border border-jarvis-border text-jarvis-cyan">
                      {hook.trigger_type}
                    </span>
                    <span
                      className={`px-1.5 py-0.5 rounded text-[10px] font-mono ${
                        hook.severity === "CRITICAL"
                          ? "bg-red-500/20 text-red-300"
                          : hook.severity === "HIGH"
                            ? "bg-amber-500/20 text-amber-300"
                            : "bg-neutral-700/60 text-neutral-300"
                      }`}
                    >
                      {hook.severity}
                    </span>
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-jarvis-surface text-neutral-400 flex items-center gap-1">
                      <ShieldCheck className="w-3 h-3" aria-hidden="true" />
                      Max T{hook.max_tier}
                    </span>
                    {hook.only_when_away && (
                      <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-amber-500/10 text-amber-300 flex items-center gap-1">
                        <UserX className="w-3 h-3" aria-hidden="true" />
                        Away Only
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-neutral-400">{hook.description}</p>
                  <div className="text-[11px] font-mono text-neutral-500 flex flex-wrap gap-3">
                    <span>ID: {hook.id}</span>
                    <span>Cooldown: {hook.cooldown_sec}s</span>
                    <span>Action: {hook.action_type}</span>
                    {hook.last_triggered_at && <span>Last fired: {new Date(hook.last_triggered_at).toLocaleTimeString()}</span>}
                  </div>
                </div>

                <div className="flex items-center gap-3 shrink-0">
                  <button
                    type="button"
                    onClick={() => triggerHook(hook.id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-jarvis-surface border border-jarvis-border text-xs font-mono text-neutral-200 hover:border-jarvis-cyan/60 hover:text-jarvis-cyan transition-colors"
                    title="Test-fire this hook now"
                  >
                    <Play className="w-3 h-3" aria-hidden="true" />
                    Test
                  </button>
                  <label className="inline-flex items-center gap-1.5 text-xs font-mono text-neutral-400 cursor-pointer">
                    <span className="sr-only">Enable {hook.name}</span>
                    <input
                      type="checkbox"
                      {...({ switch: "" } as Record<string, string>)}
                      checked={hook.enabled}
                      onChange={(e) => toggleHook(hook.id, e.target.checked)}
                    />
                  </label>
                  {confirmDeleteId === hook.id ? (
                    <button
                      type="button"
                      onClick={() => {
                        deleteHook(hook.id);
                        setConfirmDeleteId(null);
                      }}
                      className="px-2 py-1 rounded-lg bg-red-500/20 border border-red-500/50 text-[11px] font-mono text-red-300 hover:bg-red-500/30 transition-colors"
                    >
                      Confirm?
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteId(hook.id)}
                      className="p-1.5 rounded-lg text-neutral-500 hover:text-red-400 hover:bg-red-500/10 transition-colors"
                      aria-label={`Delete hook ${hook.name}`}
                    >
                      <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </section>

      {/* 5. Notifications, Hook Execution History & Voice Call Ledger */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Notification Escalation Feed */}
        <div className="p-5 rounded-xl bg-jarvis-panel border border-jarvis-border/80 space-y-3">
          <div className="flex items-center gap-2">
            <Bell className="w-4 h-4 text-jarvis-cyan" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-neutral-100">Notification Escalation Feed</h2>
          </div>
          <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
            {notifications.length === 0 ? (
              <p className="text-xs text-neutral-500">No notifications dispatched yet.</p>
            ) : (
              notifications.map((n) => (
                <div
                  key={n.id}
                  className="p-3 rounded-lg bg-jarvis-surface/70 border border-jarvis-border/60 flex items-start justify-between gap-3"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-neutral-100 truncate">{n.title}</span>
                      <span className="text-[10px] font-mono text-jarvis-cyan">{n.severity}</span>
                    </div>
                    <p className="text-xs text-neutral-400">{n.body}</p>
                    <div className="text-[10px] font-mono text-neutral-500">
                      Channels: {(n.channels_dispatched || []).join(", ") || "HUD"}
                    </div>
                  </div>
                  {n.ack_status !== "ACKED" ? (
                    <button
                      type="button"
                      onClick={() => ackNotification(n.id)}
                      className="inline-flex items-center gap-1 px-2 py-1 rounded bg-emerald-500/15 text-emerald-300 text-[11px] font-mono hover:bg-emerald-500/25 shrink-0"
                    >
                      <Check className="w-3 h-3" aria-hidden="true" />
                      Ack
                    </button>
                  ) : (
                    <span className="text-[10px] font-mono text-emerald-400 shrink-0 flex items-center gap-1">
                      <UserCheck className="w-3 h-3" aria-hidden="true" />
                      ACK
                    </span>
                  )}
                </div>
              ))
            )}
          </div>
        </div>

        {/* Recent Hook Runs & Voice Calls */}
        <div className="p-5 rounded-xl bg-jarvis-panel border border-jarvis-border/80 space-y-3">
          <div className="flex items-center gap-2">
            <Activity className="w-4 h-4 text-jarvis-cyan" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-neutral-100">Voice Call &amp; Hook Run Ledger</h2>
          </div>
          <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
            {voiceCalls.slice(0, 6).map((call) => (
              <div
                key={call.id}
                className="p-3 rounded-lg bg-jarvis-surface/80 border border-jarvis-cyan/30 space-y-1"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-mono text-jarvis-cyan flex items-center gap-1.5">
                    <PhoneCall className="w-3.5 h-3.5" aria-hidden="true" />
                    {call.direction} · {call.status}
                  </span>
                  <span className="text-[10px] font-mono text-neutral-500">{call.duration_sec}s</span>
                </div>
                <p className="text-xs text-neutral-200">{call.reason}</p>
                {call.transcript?.[0] && (
                  <p className="text-[11px] font-mono text-neutral-400 truncate">
                    {call.transcript[0].role}: {call.transcript[0].text}
                  </p>
                )}
              </div>
            ))}
            {hookRuns.slice(0, 8).map((run) => (
              <div
                key={run.id}
                className="p-2.5 rounded-lg bg-jarvis-surface/50 border border-jarvis-border/50 flex items-center justify-between gap-2 text-xs"
              >
                <div className="min-w-0">
                  <div className="font-mono text-neutral-200 truncate">
                    {run.hook_id} &larr; {run.event_topic}
                  </div>
                  {run.output_summary && (
                    <div className="text-[11px] text-neutral-400 truncate">{run.output_summary}</div>
                  )}
                </div>
                <span className="text-[10px] font-mono text-neutral-400 shrink-0 flex items-center gap-1">
                  <Clock className="w-3 h-3" aria-hidden="true" />
                  {run.latency_ms}ms · {run.status}
                </span>
              </div>
            ))}
            {voiceCalls.length === 0 && hookRuns.length === 0 && (
              <p className="text-xs text-neutral-500">No voice calls or hook runs recorded yet.</p>
            )}
          </div>
        </div>
      </section>

      {/* 6. Native <dialog> Modal for Creating a New Autonomous Hook (modern-web-guidance: dialog) */}
      <dialog
        ref={dialogRef}
        aria-labelledby={dialogTitleId}
        onClose={() => {
          if (dialogRef.current) dialogRef.current.returnValue = "";
        }}
        className="p-0 rounded-2xl bg-jarvis-panel border border-jarvis-border text-neutral-100 w-full max-w-lg shadow-2xl"
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-jarvis-border/70">
          <h2 id={dialogTitleId} className="text-base font-semibold">
            Create Autonomous Hook
          </h2>
          <button
            type="button"
            onClick={closeCreateModal}
            aria-label="Close create hook dialog"
            className="p-1 rounded-lg text-neutral-400 hover:text-neutral-100 hover:bg-jarvis-surface"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <form onSubmit={handleCreateHook} className="p-5 space-y-4">
          <div className="space-y-1">
            <label htmlFor="hook-name" className="text-xs font-mono text-neutral-400">
              Hook Name
            </label>
            <input
              id="hook-name"
              type="text"
              required
              autoFocus
              value={hookName}
              onChange={(e) => setHookName(e.target.value)}
              placeholder="e.g., Production Deploy Failure Phone Call"
              className="w-full px-3 py-2 rounded-lg bg-jarvis-surface border border-jarvis-border text-sm text-neutral-100 focus:outline-none focus:border-jarvis-cyan"
            />
          </div>

          <div className="space-y-1">
            <label htmlFor="hook-desc" className="text-xs font-mono text-neutral-400">
              Description / Prompt or Message Template
            </label>
            <input
              id="hook-desc"
              type="text"
              value={hookDesc}
              onChange={(e) => setHookDesc(e.target.value)}
              placeholder="Alert message or Hydrogen DAG prompt template..."
              className="w-full px-3 py-2 rounded-lg bg-jarvis-surface border border-jarvis-border text-sm text-neutral-100 focus:outline-none focus:border-jarvis-cyan"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <label htmlFor="hook-trigger" className="text-xs font-mono text-neutral-400">
                Trigger Type
              </label>
              <select
                id="hook-trigger"
                value={triggerType}
                onChange={(e) => handleTriggerTypeChange(e.target.value as HookRuleItem["trigger_type"])}
                className="w-full px-3 py-2 rounded-lg bg-jarvis-surface border border-jarvis-border text-sm text-neutral-100"
              >
                <option value="EVENT">EVENT</option>
                <option value="CRON">CRON</option>
                <option value="INTERVAL">INTERVAL</option>
                <option value="WEBHOOK">WEBHOOK</option>
                <option value="PRESENCE">PRESENCE</option>
              </select>
            </div>

            <div className="space-y-1">
              <label htmlFor="hook-trigger-val" className="text-xs font-mono text-neutral-400">
                Topic / Cron / Interval (s)
              </label>
              <input
                id="hook-trigger-val"
                type="text"
                value={triggerValue}
                onChange={(e) => setTriggerValue(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-jarvis-surface border border-jarvis-border text-sm font-mono text-neutral-100"
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div className="space-y-1">
              <label htmlFor="hook-action" className="text-xs font-mono text-neutral-400">
                Action
              </label>
              <select
                id="hook-action"
                value={actionType}
                onChange={(e) => setActionType(e.target.value as HookRuleItem["action_type"])}
                className="w-full px-3 py-2 rounded-lg bg-jarvis-surface border border-jarvis-border text-sm text-neutral-100"
              >
                <option value="NOTIFY">NOTIFY</option>
                <option value="CALL_USER">CALL_USER</option>
                <option value="DAG_COMMAND">DAG_COMMAND</option>
                <option value="PROTOCOL">PROTOCOL</option>
              </select>
            </div>

            <div className="space-y-1">
              <label htmlFor="hook-severity" className="text-xs font-mono text-neutral-400">
                Severity
              </label>
              <select
                id="hook-severity"
                value={severity}
                onChange={(e) => setSeverity(e.target.value as HookRuleItem["severity"])}
                className="w-full px-3 py-2 rounded-lg bg-jarvis-surface border border-jarvis-border text-sm text-neutral-100"
              >
                <option value="INFO">INFO</option>
                <option value="NORMAL">NORMAL</option>
                <option value="HIGH">HIGH</option>
                <option value="CRITICAL">CRITICAL</option>
              </select>
            </div>

            <div className="space-y-1">
              <label htmlFor="hook-cooldown" className="text-xs font-mono text-neutral-400">
                Cooldown (s)
              </label>
              <input
                id="hook-cooldown"
                type="number"
                min={0}
                value={cooldownSec}
                onChange={(e) => setCooldownSec(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-lg bg-jarvis-surface border border-jarvis-border text-sm font-mono text-neutral-100"
              />
            </div>
          </div>

          {actionType === "PROTOCOL" && (
            <div className="space-y-1">
              <label htmlFor="hook-protocol" className="text-xs font-mono text-neutral-400">
                Target Protocol
              </label>
              <select
                id="hook-protocol"
                value={protocolId}
                onChange={(e) => setProtocolId(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-jarvis-surface border border-jarvis-border text-sm font-mono text-neutral-100"
              >
                <option value="PROTOCOL_01_MORNING_BOOT">PROTOCOL_01_MORNING_BOOT</option>
                <option value="PROTOCOL_02_DEEP_SPRINT">PROTOCOL_02_DEEP_SPRINT</option>
                <option value="PROTOCOL_03_ACADEMIC_ATTACK">PROTOCOL_03_ACADEMIC_ATTACK</option>
                <option value="PROTOCOL_04_PRE_CLASS_ALERT">PROTOCOL_04_PRE_CLASS_ALERT</option>
                <option value="PROTOCOL_05_DAVINCI_BUILD_WATCH">PROTOCOL_05_DAVINCI_BUILD_WATCH</option>
                <option value="PROTOCOL_06_SIRI_DESK_PREWARM">PROTOCOL_06_SIRI_DESK_PREWARM</option>
                <option value="PROTOCOL_07_CONTEXT_SWITCH">PROTOCOL_07_CONTEXT_SWITCH</option>
                <option value="PROTOCOL_08_NIGHT_SHUTDOWN">PROTOCOL_08_NIGHT_SHUTDOWN</option>
              </select>
            </div>
          )}

          <label className="flex items-center justify-between p-3 rounded-lg bg-jarvis-surface/70 border border-jarvis-border/60 text-xs text-neutral-300 cursor-pointer">
            <span>Only fire when I am AWAY or IDLE</span>
            <input
              type="checkbox"
              {...({ switch: "" } as Record<string, string>)}
              checked={onlyWhenAway}
              onChange={(e) => setOnlyWhenAway(e.target.checked)}
            />
          </label>

          <div className="flex justify-end gap-2.5 pt-2">
            <button
              type="button"
              onClick={closeCreateModal}
              className="px-4 py-2 rounded-lg bg-jarvis-surface border border-jarvis-border text-sm text-neutral-300 hover:text-neutral-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-jarvis-cyan text-neutral-950 font-semibold text-sm hover:opacity-90"
            >
              Save Hook
            </button>
          </div>
        </form>
      </dialog>
    </motion.div>
  );
}
