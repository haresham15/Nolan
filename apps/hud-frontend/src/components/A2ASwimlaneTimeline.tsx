"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  FileCode2,
  GitBranch,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
} from "lucide-react";
import { A2AMessage, A2APerformative, useNolanHudStore } from "@/store/hudStore";

const PERFORMATIVE_STYLES: Record<
  A2APerformative,
  { label: string; badgeClass: string; connectorClass: string }
> = {
  DELEGATE: {
    label: "DELEGATE",
    badgeClass: "text-[#00E5FF] border-[#00E5FF]/40 bg-[#00E5FF]/10",
    connectorClass: "text-[#00E5FF]",
  },
  CRITIQUE: {
    label: "CRITIQUE",
    badgeClass: "text-[#F4F7FB] border-[#2563EB]/60 bg-[#2563EB]/20",
    connectorClass: "text-[#2563EB]",
  },
  REQUEST_CONTEXT: {
    label: "REQUEST CONTEXT",
    badgeClass: "text-[#00E5FF] border-[#2563EB]/45 bg-[#121721]",
    connectorClass: "text-[#00E5FF]",
  },
  ARTIFACT_HANDOFF: {
    label: "ARTIFACT HANDOFF",
    badgeClass: "text-emerald-300 border-emerald-500/40 bg-emerald-500/10",
    connectorClass: "text-emerald-400",
  },
  ESCALATE: {
    label: "ESCALATE",
    badgeClass: "text-[#FF4D1C] border-[#FF4D1C]/50 bg-[#FF4D1C]/15",
    connectorClass: "text-[#FF4D1C]",
  },
};

/**
 * Groups flat A2A messages by `thread_id` and sorts each thread's hops ascending.
 */
export function groupA2AMessagesByThread(
  messages: A2AMessage[]
): Record<string, A2AMessage[]> {
  const grouped: Record<string, A2AMessage[]> = {};
  for (const msg of messages) {
    const key = msg.thread_id || "default";
    if (!grouped[key]) {
      grouped[key] = [];
    }
    grouped[key].push(msg);
  }

  for (const threadId of Object.keys(grouped)) {
    grouped[threadId].sort((a, b) => {
      const hopDiff = (a.guardrails?.hop_count ?? 0) - (b.guardrails?.hop_count ?? 0);
      if (hopDiff !== 0) return hopDiff;
      const timeDiff = Date.parse(a.created_at || "") - Date.parse(b.created_at || "");
      if (!Number.isNaN(timeDiff) && timeDiff !== 0) return timeDiff;
      return a.msg_id.localeCompare(b.msg_id);
    });
  }

  return grouped;
}

/**
 * Extracts a concise human-readable label from a workspace or artifact URI.
 */
export function formatArtifactUriLabel(uri: string): string {
  const cleaned = uri.trim().replace(/\/+$/, "");
  const segments = cleaned.split("/");
  return segments[segments.length - 1] || uri;
}

export interface RevertFeedbackState {
  ok: boolean;
  message: string;
}

/**
 * Converts a thread-revert response payload into a typed status banner state.
 */
export function resolveRevertFeedback(
  res?: { success?: boolean; summary?: string; error?: string } | null
): RevertFeedbackState {
  if (res && res.success === false) {
    return {
      ok: false,
      message: res.error || "Revert failed",
    };
  }
  return {
    ok: true,
    message: res?.summary || "Thread reverted",
  };
}

/**
 * Converts a rejected thread-revert promise error into a typed failure status.
 */
export function resolveRevertError(err: unknown): RevertFeedbackState {
  const msg = err instanceof Error ? err.message : String(err);
  return {
    ok: false,
    message: msg || "Revert failed",
  };
}

interface A2ASwimlaneTimelineProps {
  messages?: A2AMessage[];
  onRevertThread?: (threadId: string) => Promise<unknown>;
  compact?: boolean;
}

export function A2ASwimlaneTimeline({
  messages: propMessages,
  onRevertThread,
  compact = false,
}: A2ASwimlaneTimelineProps) {
  const storeMessages = useNolanHudStore((s) => s.a2aMessages);
  const fetchA2AMessages = useNolanHudStore((s) => s.fetchA2AMessages);
  const storeRevertThread = useNolanHudStore((s) => s.revertThread);
  const threadUndoHistory = useNolanHudStore((s) => s.threadUndoHistory);

  const [revertingId, setRevertingId] = useState<string | null>(null);
  const [revertFeedback, setRevertFeedback] = useState<Record<string, RevertFeedbackState>>({});
  const [refreshing, setRefreshing] = useState(false);

  const messages = propMessages ?? storeMessages;

  useEffect(() => {
    if (!propMessages) {
      void fetchA2AMessages();
    }
  }, [propMessages, fetchA2AMessages]);

  const orderedThreads = useMemo(() => {
    const grouped = groupA2AMessagesByThread(messages);
    return Object.entries(grouped).sort(([, aMsgs], [, bMsgs]) => {
      const aLatest = Date.parse(aMsgs[aMsgs.length - 1]?.created_at || "") || 0;
      const bLatest = Date.parse(bMsgs[bMsgs.length - 1]?.created_at || "") || 0;
      return bLatest - aLatest;
    });
  }, [messages]);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await fetchA2AMessages();
    } finally {
      setRefreshing(false);
    }
  };

  const handleRevert = async (threadId: string) => {
    setRevertingId(threadId);
    try {
      const fn = onRevertThread ?? storeRevertThread;
      const res = (await fn(threadId)) as { success?: boolean; summary?: string; error?: string } | undefined;
      setRevertFeedback((prev) => ({
        ...prev,
        [threadId]: resolveRevertFeedback(res),
      }));
    } catch (err) {
      setRevertFeedback((prev) => ({
        ...prev,
        [threadId]: resolveRevertError(err),
      }));
    } finally {
      setRevertingId(null);
    }
  };

  return (
    <section
      aria-label="A2A agent swimlane timeline"
      className="nolan-glass-panel rounded-xl p-4 space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-3">
        <div className="flex items-center gap-2">
          <GitBranch className="w-4 h-4 text-[#00E5FF]" aria-hidden="true" />
          <h2 className="font-mono text-xs uppercase tracking-wider text-[#F4F7FB] font-semibold">
            A2A Mesh Swimlanes ({orderedThreads.length})
          </h2>
        </div>

        <button
          type="button"
          onClick={() => void handleRefresh()}
          disabled={refreshing}
          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#121721] border border-white/10 hover:border-[#00E5FF]/50 text-[11px] font-mono text-[#F4F7FB] transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF]"
        >
          <RefreshCw
            className={`w-3 h-3 text-[#00E5FF] ${refreshing ? "animate-spin motion-reduce:animate-none" : ""}`}
            aria-hidden="true"
          />
          <span>Sync Mesh</span>
        </button>
      </div>

      {orderedThreads.length === 0 ? (
        <div className="py-8 text-center rounded-lg bg-[#0D1117]/80 border border-white/10">
          <p className="text-xs font-mono text-[#8492A6]">
            No active A2A peer threads recorded. Delegations, critiques, and artifact handoffs appear here as horizontal lanes.
          </p>
        </div>
      ) : (
        <div className={`space-y-4 ${compact ? "max-h-[360px] overflow-y-auto pr-1" : ""}`}>
          {orderedThreads.map(([threadId, hops]) => {
            const agents = Array.from(
              new Set(hops.flatMap((m) => [m.from_agent, m.to_agent]).filter(Boolean))
            );
            const latestHop = hops[hops.length - 1];
            const hasEscalation = hops.some((h) => h.performative === "ESCALATE");
            const feedback = revertFeedback[threadId];
            const historyReverted = threadUndoHistory.some(
              (rec) => rec.thread_id === threadId && rec.success
            );
            const displayFeedback: RevertFeedbackState | null =
              feedback ?? (historyReverted ? { ok: true, message: "Reverted" } : null);

            return (
              <div
                key={threadId}
                className={`rounded-lg border bg-[#0D1117]/90 p-3 space-y-3 ${
                  hasEscalation ? "border-[#FF4D1C]/50" : "border-white/10"
                }`}
              >
                {/* Thread Header */}
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-2">
                  <div className="flex flex-wrap items-center gap-2 min-w-0">
                    <span className="text-xs font-mono font-semibold text-[#F4F7FB] truncate">
                      Thread {threadId}
                    </span>
                    <span className="text-[11px] font-mono text-[#00E5FF]">
                      {hops.length} {hops.length === 1 ? "hop" : "hops"}
                    </span>
                    {latestHop?.guardrails && (
                      <span className="text-[11px] font-mono text-[#8492A6]">
                        Budget: {latestHop.guardrails.remaining_token_budget.toLocaleString()} tok
                      </span>
                    )}
                    {hasEscalation && (
                      <span className="inline-flex items-center gap-1 text-[11px] font-mono text-[#FF4D1C]">
                        <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
                        Escalated
                      </span>
                    )}
                    {displayFeedback && (
                      <span
                        className={`inline-flex items-center gap-1 text-[11px] font-mono ${
                          displayFeedback.ok ? "text-emerald-300" : "text-[#FF4D1C]"
                        }`}
                      >
                        {displayFeedback.ok ? (
                          <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                        ) : (
                          <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
                        )}
                        {displayFeedback.message}
                      </span>
                    )}
                  </div>

                  <button
                    type="button"
                    onClick={() => void handleRevert(threadId)}
                    disabled={revertingId === threadId}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#121721] border border-[#FF4D1C]/40 hover:bg-[#FF4D1C]/15 text-[11px] font-mono text-[#F4F7FB] transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#FF4D1C] disabled:opacity-50"
                    title="Revert workspace changes associated with this A2A thread"
                  >
                    <RotateCcw
                      className={`w-3 h-3 text-[#FF4D1C] ${
                        revertingId === threadId ? "animate-spin motion-reduce:animate-none" : ""
                      }`}
                      aria-hidden="true"
                    />
                    <span>{revertingId === threadId ? "Reverting..." : "Revert Thread"}</span>
                  </button>
                </div>

                {/* Horizontal Swimlanes: 1 row per agent, 1 column per ordered hop */}
                <div className="overflow-x-auto pb-1">
                  <div
                    className="grid gap-2 min-w-max"
                    style={{
                      gridTemplateColumns: `160px repeat(${hops.length}, minmax(230px, 1fr))`,
                    }}
                  >
                    {/* Column Header Row */}
                    <div className="text-[10px] font-mono uppercase tracking-wider text-[#8492A6] px-2 py-1">
                      Agent Lane
                    </div>
                    {hops.map((hop) => (
                      <div
                        key={`hdr-${hop.msg_id}`}
                        className="flex items-center justify-between text-[10px] font-mono text-[#8492A6] px-2 py-1 border-b border-white/10"
                      >
                        <span>
                          Hop {hop.guardrails?.hop_count ?? "?"}/{hop.guardrails?.max_hops ?? "?"}
                        </span>
                        <span>{hop.from_agent} -&gt; {hop.to_agent}</span>
                      </div>
                    ))}

                    {/* Agent Rows */}
                    {agents.map((agentId) => (
                      <React.Fragment key={`lane-${threadId}-${agentId}`}>
                        <div className="flex items-center gap-2 px-2.5 py-2 rounded bg-[#121721] border border-white/10 text-xs font-mono text-[#F4F7FB] self-stretch">
                          <span
                            aria-hidden="true"
                            className="w-2 h-2 rounded-full bg-[#00E5FF] shrink-0"
                          />
                          <span className="truncate" title={agentId}>
                            {agentId}
                          </span>
                        </div>

                        {hops.map((hop) => {
                          const isSender = hop.from_agent === agentId;
                          const isReceiver = hop.to_agent === agentId;
                          const style =
                            PERFORMATIVE_STYLES[hop.performative] ||
                            PERFORMATIVE_STYLES.DELEGATE;

                          if (isSender) {
                            return (
                              <div
                                key={`cell-${hop.msg_id}-${agentId}`}
                                className="rounded bg-[#121721]/95 border border-white/10 p-2.5 space-y-1.5 flex flex-col justify-between"
                              >
                                <div className="flex items-center justify-between gap-2">
                                  <span
                                    className={`px-1.5 py-0.5 rounded border text-[10px] font-mono font-semibold ${style.badgeClass}`}
                                  >
                                    {style.label}
                                  </span>
                                  <span
                                    className={`inline-flex items-center gap-1 text-[10px] font-mono ${style.connectorClass}`}
                                  >
                                    <ArrowRight className="w-3 h-3" aria-hidden="true" />
                                    <span className="truncate max-w-[100px]" title={hop.to_agent}>
                                      {hop.to_agent}
                                    </span>
                                  </span>
                                </div>

                                <p className="text-xs text-[#F4F7FB] leading-snug line-clamp-2">
                                  {hop.payload?.summary || "No summary provided"}
                                </p>

                                {hop.payload?.artifact_uris && hop.payload.artifact_uris.length > 0 && (
                                  <div className="flex flex-wrap gap-1 pt-0.5">
                                    {hop.payload.artifact_uris.map((uri) => (
                                      <span
                                        key={uri}
                                        title={uri}
                                        className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-[#0D1117] border border-white/10 text-[10px] font-mono text-[#00E5FF]"
                                      >
                                        <FileCode2 className="w-3 h-3 shrink-0" aria-hidden="true" />
                                        <span className="truncate max-w-[140px]">
                                          {formatArtifactUriLabel(uri)}
                                        </span>
                                      </span>
                                    ))}
                                  </div>
                                )}
                              </div>
                            );
                          }

                          if (isReceiver) {
                            return (
                              <div
                                key={`cell-${hop.msg_id}-${agentId}`}
                                className="rounded border border-dashed border-[#2563EB]/40 bg-[#2563EB]/5 px-2.5 py-2 flex items-center justify-between text-[11px] font-mono text-[#8492A6]"
                              >
                                <span className="truncate">
                                  Inbox from {hop.from_agent}
                                </span>
                                <span className="text-[#00E5FF] shrink-0">
                                  {hop.guardrails?.hop_count ?? "?"}/{hop.guardrails?.max_hops ?? "?"}
                                </span>
                              </div>
                            );
                          }

                          return (
                            <div
                              key={`cell-${hop.msg_id}-${agentId}`}
                              className="rounded border border-white/5 bg-[#06080C]/40 px-2 py-2 flex items-center justify-center"
                            >
                              <span className="h-px w-full bg-white/10" aria-hidden="true" />
                            </div>
                          );
                        })}
                      </React.Fragment>
                    ))}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
