"use client";

import React, { useState, useRef, useEffect } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import {
  Send,
  Camera,
  Paperclip,
  Sparkles,
  Bot,
  User,
  Clock,
  CheckCircle2,
  AlertCircle,
  ShieldAlert,
  Loader2,
  Terminal,
  PanelRightOpen,
  ArrowRight,
  RotateCcw,
} from "lucide-react";

export function CommandView() {
  const {
    messages,
    sendCommand,
    commandState,
    currentDag,
    setInspectorOpen,
    inspectorOpen,
    setInspectorTab,
    pendingGates,
    setApprovalModalGate,
  } = useJarvisHudStore();

  const [inputPrompt, setInputPrompt] = useState("");
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const scrollContainerRef = useRef<HTMLDivElement | null>(null);
  const [shouldAutoScroll, setShouldAutoScroll] = useState(true);

  // Auto-scroll logic: only when user is near bottom
  const handleScroll = () => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const isNearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 120;
    setShouldAutoScroll(isNearBottom);
  };

  useEffect(() => {
    if (shouldAutoScroll) {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, commandState, shouldAutoScroll]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputPrompt.trim()) return;
    sendCommand(inputPrompt, "TEXT");
    setInputPrompt("");
  };

  // State machine progress badge
  const renderStateBadge = () => {
    switch (commandState) {
      case "classifying":
        return (
          <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-jarvis-panel border border-jarvis-border text-xs font-mono text-jarvis-cyan animate-pulse">
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
            <span>Hydrogen: Classifying intent & triage (&lt;80ms)...</span>
          </div>
        );
      case "planning":
        return (
          <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-jarvis-panel border border-jarvis-border text-xs font-mono text-jarvis-gold animate-pulse">
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
            <span>Argon: Synthesizing multi-agent DAG task graph...</span>
          </div>
        );
      case "executing":
        return (
          <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-jarvis-panel border border-jarvis-cyan/40 text-xs font-mono text-jarvis-cyan">
            <Loader2 className="w-3.5 h-3.5 animate-spin text-jarvis-cyan" />
            <span>Executing subagent nodes across MCP bridges...</span>
            <button
              onClick={() => {
                setInspectorOpen(true);
                setInspectorTab("plan");
              }}
              className="ml-2 underline hover:text-white"
            >
              Inspect DAG →
            </button>
          </div>
        );
      case "waiting_approval":
        return (
          <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-amber-500/15 border border-amber-500/40 text-xs font-mono text-amber-300">
            <ShieldAlert className="w-3.5 h-3.5 text-amber-400 animate-pulse" />
            <span>Waiting for authorization</span>
            {pendingGates.length > 0 && (
              <button
                onClick={() => setApprovalModalGate(pendingGates[0])}
                className="ml-2 px-2 py-0.5 rounded bg-amber-400 text-neutral-950 font-bold hover:bg-amber-300"
              >
                Review Gate
              </button>
            )}
          </div>
        );
      case "completed":
        return (
          <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-xs font-mono text-emerald-400">
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>Completed nominal</span>
          </div>
        );
      case "failed":
        return (
          <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-red-500/10 border border-red-500/30 text-xs font-mono text-red-400">
            <AlertCircle className="w-3.5 h-3.5" />
            <span>Execution halted / aborted</span>
          </div>
        );
      default:
        return (
          <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-jarvis-panel border border-jarvis-border/60 text-xs font-mono text-neutral-400">
            <span className="w-2 h-2 rounded-full bg-emerald-400" />
            <span>Ready for instruction</span>
          </div>
        );
    }
  };

  return (
    <div className="flex flex-col h-[calc(100vh-8.5rem)] max-w-5xl mx-auto w-full select-none font-sans">
      {/* Top Context & State Machine Bar */}
      <div className="flex items-center justify-between pb-3 border-b border-jarvis-border/60 mb-3 shrink-0">
        <div className="flex items-center gap-3">
          <span className="font-sans font-bold text-sm text-neutral-200">
            Command Stream
          </span>
          {renderStateBadge()}
        </div>

        {!inspectorOpen && currentDag && (
          <button
            onClick={() => {
              setInspectorOpen(true);
              setInspectorTab("plan");
            }}
            className="flex items-center gap-1.5 text-xs font-mono text-jarvis-cyan hover:underline"
          >
            <span>Inspect Plan</span>
            <PanelRightOpen className="w-3.5 h-3.5" />
          </button>
        )}
      </div>

      {/* Main Message Stream */}
      <div
        ref={scrollContainerRef}
        onScroll={handleScroll}
        className="flex-1 overflow-y-auto space-y-4 pr-2 select-text"
      >
        {messages.map((msg) => {
          const isUser = msg.sender === "USER";
          const isSubagent = msg.sender === "SUBAGENT";

          return (
            <div
              key={msg.id}
              className={`flex items-start gap-3.5 ${
                isUser ? "flex-row-reverse" : "flex-row"
              }`}
            >
              {/* Avatar Icon */}
              <div
                className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border select-none ${
                  isUser
                    ? "bg-jarvis-card border-jarvis-border text-neutral-200"
                    : isSubagent
                    ? "bg-jarvis-panel border-jarvis-border text-amber-400"
                    : "bg-jarvis-cyan/15 border-jarvis-cyan/40 text-jarvis-cyan shadow-[0_0_10px_rgba(56,189,248,0.2)]"
                }`}
              >
                {isUser ? (
                  <User className="w-4 h-4" />
                ) : isSubagent ? (
                  <Sparkles className="w-4 h-4" />
                ) : (
                  <Bot className="w-4 h-4" />
                )}
              </div>

              {/* Message Bubble with Readable 15-16px Typography */}
              <div
                className={`max-w-2xl rounded-2xl px-5 py-3.5 text-[15px] leading-relaxed shadow-sm ${
                  isUser
                    ? "bg-jarvis-panel border border-jarvis-border text-neutral-100"
                    : isSubagent
                    ? "bg-jarvis-surface/90 border border-jarvis-border/80 text-neutral-200"
                    : "bg-jarvis-panel/90 border border-jarvis-border/80 text-neutral-100"
                }`}
              >
                {/* Meta header */}
                <div className="flex items-center justify-between gap-4 mb-1.5 text-xs font-mono text-neutral-400 select-none">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-neutral-300">
                      {isUser ? "You" : isSubagent ? "Subagent Node" : "J.A.R.V.I.S."}
                    </span>
                    {msg.modelBadge && (
                      <span className="text-[10px] px-1.5 py-0.2 rounded bg-jarvis-cyan/10 text-jarvis-cyan border border-jarvis-cyan/30">
                        {msg.modelBadge}
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] text-neutral-500">{msg.timestamp}</span>
                </div>

                {/* Message Body */}
                <div className="whitespace-pre-wrap font-sans text-neutral-200 font-normal">
                  {msg.text}
                </div>
              </div>
            </div>
          );
        })}
        <div ref={messagesEndRef} />
      </div>

      {/* Pinned Composer within Flow (Never occluded!) */}
      <div className="pt-3 border-t border-jarvis-border/60 shrink-0 select-none">
        <form onSubmit={handleSubmit} className="relative">
          <div className="flex items-center rounded-xl bg-jarvis-surface border border-jarvis-border focus-within:border-jarvis-cyan/70 focus-within:ring-1 focus-within:ring-jarvis-cyan/30 transition-all p-1.5 shadow-md">
            <input
              type="text"
              value={inputPrompt}
              onChange={(e) => setInputPrompt(e.target.value)}
              placeholder="Send instruction, refactoring task, academic query, or device command..."
              className="flex-1 bg-transparent px-4 py-2 text-sm text-neutral-100 placeholder-neutral-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={!inputPrompt.trim()}
              className="px-4 py-2 rounded-lg bg-jarvis-cyan hover:bg-jarvis-cyan/90 disabled:opacity-40 disabled:cursor-not-allowed text-neutral-950 font-sans font-semibold text-xs flex items-center gap-1.5 transition-colors shadow-sm"
            >
              <Send className="w-3.5 h-3.5" />
              <span>Send</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
