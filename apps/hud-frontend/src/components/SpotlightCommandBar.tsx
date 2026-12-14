"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  AgentCapability,
  AntigravityProject,
  WorkspaceId,
  useNolanHudStore,
} from "@/store/hudStore";
import {
  AlertOctagon,
  Bot,
  CornerDownLeft,
  FolderGit2,
  Mic,
  Search,
  Send,
  Sparkles,
  Terminal,
  X,
} from "lucide-react";

export type ParsedSpotlightInput =
  | { kind: "a2a"; toAgent: string; message: string }
  | { kind: "command"; text: string };

/**
 * Parses `@<agent> <message>` A2A dispatch syntax vs standard Spotlight command queries.
 */
export function parseSpotlightInput(rawInput: string): ParsedSpotlightInput {
  const trimmed = rawInput.trim();
  if (trimmed.startsWith("@")) {
    const match = trimmed.match(/^@([a-zA-Z0-9._-]+)\s+([\s\S]+)$/);
    if (match) {
      const toAgent = match[1];
      const message = match[2].trim();
      if (toAgent && message.length > 0) {
        return { kind: "a2a", toAgent, message };
      }
    }
  }
  return { kind: "command", text: trimmed };
}

export interface SpotlightEntry {
  id: string;
  kind: "a2a" | "agent" | "repo" | "protocol" | "command";
  label: string;
  subtitle: string;
  keywords?: string[];
  protocolId?: string;
  projectPath?: string;
  isActiveRepo?: boolean;
  agentId?: string;
  online?: boolean;
  toAgent?: string;
  message?: string;
  commandText?: string;
  workspaceTarget?: WorkspaceId;
  actionId?: "toggle-drawer" | "emergency-abort";
}

interface BuiltinProtocol {
  id: string;
  label: string;
  subtitle: string;
  keywords: string[];
}

const BUILTIN_PROTOCOLS: BuiltinProtocol[] = [
  {
    id: "PROTOCOL_02_DEEP_SPRINT",
    label: "Deep Sprint",
    subtitle: "Focus desk lights, tile IDE, activate coding telemetry",
    keywords: ["deep", "sprint", "focus", "code", "protocol"],
  },
  {
    id: "PROTOCOL_01_MORNING_BOOT",
    label: "Morning Briefing",
    subtitle: "Hydrate calendar, Canvas assignments, and system health",
    keywords: ["morning", "briefing", "boot", "daily", "protocol"],
  },
  {
    id: "PROTOCOL_08_NIGHT_SHUTDOWN",
    label: "Night Sleep Mode",
    subtitle: "Dim lighting, checkpoint tasks, enter quiet hours",
    keywords: ["night", "sleep", "shutdown", "protocol"],
  },
];

const WORKSPACE_COMMANDS: SpotlightEntry[] = [
  {
    id: "cmd-cinema-lighting",
    kind: "command",
    label: "Cinema Lighting",
    subtitle: "Set room lights to cinema mode",
    keywords: ["cinema", "lights", "iot", "lighting"],
    commandText: "Set room lights to cinema mode",
  },
  {
    id: "cmd-ws-mission",
    kind: "command",
    label: "Workspace: Mission",
    subtitle: "Switch to 1.Mission (Orb, Stream, Screen, Overview)",
    keywords: ["mission", "orb", "screen", "workspace"],
    workspaceTarget: "mission",
  },
  {
    id: "cmd-ws-work",
    kind: "command",
    label: "Workspace: Work",
    subtitle: "Switch to 2.Work (Repos, Study, Diff)",
    keywords: ["work", "repos", "study", "diff", "workspace"],
    workspaceTarget: "work",
  },
  {
    id: "cmd-ws-fleet",
    kind: "command",
    label: "Workspace: Fleet",
    subtitle: "Switch to 3.Fleet (A2A Swimlane, Runs, Agents, Autonomy)",
    keywords: ["fleet", "a2a", "agents", "runs", "autonomy"],
    workspaceTarget: "fleet",
  },
  {
    id: "cmd-ws-system",
    kind: "command",
    label: "Workspace: System",
    subtitle: "Switch to 4.System (Memory, Integrations, HomeLab, Settings)",
    keywords: ["system", "homelab", "memory", "settings", "integrations"],
    workspaceTarget: "system",
  },
  {
    id: "cmd-toggle-drawer",
    kind: "command",
    label: "Toggle Contextual Action Drawer",
    subtitle: "Pin or collapse right-hand contextual drawer (Ctrl+I)",
    keywords: ["drawer", "inspector", "pin", "gates"],
    actionId: "toggle-drawer",
  },
  {
    id: "cmd-emergency-abort",
    kind: "command",
    label: "Emergency Abort All Tasks",
    subtitle: "Halt subagents, computer use, and pending gates (F12)",
    keywords: ["abort", "kill", "stop", "emergency", "f12"],
    actionId: "emergency-abort",
  },
];

function fuzzyMatchScore(needle: string, haystack: string): number {
  const q = needle.toLowerCase();
  const h = haystack.toLowerCase();
  if (!q) return 1;
  if (h === q) return 1000;
  if (h.startsWith(q)) return 750 - (h.length - q.length);
  const idx = h.indexOf(q);
  if (idx !== -1) return 500 - idx;

  // Ordered subsequence match
  let qi = 0;
  let consecutive = 0;
  let score = 0;
  for (let hi = 0; hi < h.length && qi < q.length; hi += 1) {
    if (h[hi] === q[qi]) {
      qi += 1;
      consecutive += 1;
      score += 10 + consecutive * 4;
    } else {
      consecutive = 0;
    }
  }
  return qi === q.length ? score : 0;
}

function scoreEntry(query: string, entry: SpotlightEntry): number {
  const fields = [entry.label, entry.subtitle, ...(entry.keywords ?? [])];
  let best = 0;
  for (const field of fields) {
    const s = fuzzyMatchScore(query, field);
    if (s > best) best = s;
  }
  return best;
}

/**
 * Fuzzy-filters protocols, repos (`projects`), registered A2A agents (`capabilities`),
 * workspace commands, and direct `@<agent> <message>` dispatches.
 */
export function filterSpotlightEntries(
  query: string,
  projects: AntigravityProject[],
  capabilities: AgentCapability[]
): SpotlightEntry[] {
  const trimmed = query.trim();
  const parsed = parseSpotlightInput(trimmed);

  const protocolEntries: SpotlightEntry[] = BUILTIN_PROTOCOLS.map((p) => ({
    id: `protocol-${p.id}`,
    kind: "protocol",
    label: p.label,
    subtitle: p.subtitle,
    keywords: [p.id, ...p.keywords],
    protocolId: p.id,
  }));

  const repoEntries: SpotlightEntry[] = projects.map((proj) => ({
    id: `repo-${proj.id || proj.path}`,
    kind: "repo",
    label: proj.name,
    subtitle: `${proj.branch} · ${proj.path}`,
    keywords: [proj.name, proj.branch, proj.description, ...proj.tech_stack, "repo", "switch"],
    projectPath: proj.path,
    isActiveRepo: proj.is_active,
  }));

  const agentEntries: SpotlightEntry[] = capabilities.map((cap) => ({
    id: `agent-${cap.agent_id}`,
    kind: "agent",
    label: `@${cap.agent_id}`,
    subtitle: `${cap.display_name || cap.agent_id} · ${cap.cost_tier} · ${cap.skills.join(", ") || "general"}`,
    keywords: [cap.agent_id, cap.display_name || "", ...cap.skills, cap.cost_tier, "a2a"],
    agentId: cap.agent_id,
    online: cap.online,
  }));

  if (parsed.kind === "a2a") {
    const directEntry: SpotlightEntry = {
      id: `a2a-direct-${parsed.toAgent}`,
      kind: "a2a",
      label: `Dispatch A2A to @${parsed.toAgent}`,
      subtitle: parsed.message,
      toAgent: parsed.toAgent,
      message: parsed.message,
    };
    const matchingAgents = agentEntries.filter(
      (a) => fuzzyMatchScore(parsed.toAgent, a.agentId || "") > 0
    );
    return [directEntry, ...matchingAgents];
  }

  // When user begins typing `@agent` without a message yet, prioritize matching A2A peers
  if (trimmed.startsWith("@")) {
    const agentNeedle = trimmed.slice(1).trim();
    const rankedAgents = agentEntries
      .map((entry) => ({
        entry,
        score: agentNeedle ? scoreEntry(agentNeedle, entry) : entry.online ? 200 : 100,
      }))
      .filter((item) => item.score > 0)
      .sort((a, b) => b.score - a.score)
      .map((item) => item.entry);
    return rankedAgents;
  }

  const allEntries: SpotlightEntry[] = [
    ...protocolEntries,
    ...repoEntries,
    ...agentEntries,
    ...WORKSPACE_COMMANDS,
  ];

  if (!trimmed) {
    return allEntries.slice(0, 12);
  }

  const ranked = allEntries
    .map((entry) => ({ entry, score: scoreEntry(trimmed, entry) }))
    .filter((item) => item.score > 0)
    .sort((a, b) => b.score - a.score)
    .map((item) => item.entry);

  ranked.push({
    id: "cmd-raw-dispatch",
    kind: "command",
    label: `Execute "${trimmed}"`,
    subtitle: "Send prompt to N.O.L.A.N. orchestration daemon",
    commandText: trimmed,
  });

  return ranked;
}

export type SpotlightSubmitResolution =
  | { mode: "entry"; entry: SpotlightEntry }
  | { mode: "a2a"; toAgent: string; message: string }
  | { mode: "command"; text: string }
  | { mode: "noop" };

/**
 * Resolves Enter-key submission in Spotlight: prioritizes the highlighted entry
 * (e.g., an arrow-selected `@agent` candidate) before falling back to raw input parsing.
 */
export function resolveSpotlightSubmit(
  query: string,
  entries: SpotlightEntry[],
  selectedIndex: number
): SpotlightSubmitResolution {
  const activeEntry = entries[selectedIndex];
  if (activeEntry) {
    return { mode: "entry", entry: activeEntry };
  }

  const parsed = parseSpotlightInput(query);
  if (parsed.kind === "a2a") {
    return { mode: "a2a", toAgent: parsed.toAgent, message: parsed.message };
  }
  if (parsed.text.length > 0) {
    return { mode: "command", text: parsed.text };
  }
  return { mode: "noop" };
}

export function SpotlightCommandBar() {
  const spotlightOpen = useNolanHudStore((s) => s.spotlightOpen);
  const setSpotlightOpen = useNolanHudStore((s) => s.setSpotlightOpen);
  const sendCommand = useNolanHudStore((s) => s.sendCommand);
  const triggerProtocol = useNolanHudStore((s) => s.triggerProtocol);
  const projects = useNolanHudStore((s) => s.projects);
  const capabilities = useNolanHudStore((s) => s.capabilities);
  const selectProject = useNolanHudStore((s) => s.selectProject);
  const dispatchA2AMessage = useNolanHudStore((s) => s.dispatchA2AMessage);
  const setActiveWorkspace = useNolanHudStore((s) => s.setActiveWorkspace);
  const toggleInspector = useNolanHudStore((s) => s.toggleInspector);
  const emergencyAbort = useNolanHudStore((s) => s.emergencyAbort);
  const requestVoiceToggle = useNolanHudStore((s) => s.requestVoiceToggle);

  const [query, setQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const isCtrlShiftSpace =
        e.ctrlKey && e.shiftKey && (e.code === "Space" || e.key === " ");
      const isCtrlK = (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k";
      const isAltSpace = e.altKey && (e.code === "Space" || e.key === " ");
      const isCtrlJ = (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "j";

      if (isCtrlShiftSpace || isCtrlK || isAltSpace || isCtrlJ) {
        e.preventDefault();
        setSpotlightOpen(!spotlightOpen);
        return;
      }

      if (e.key === "Escape" && spotlightOpen) {
        e.preventDefault();
        e.stopPropagation();
        e.stopImmediatePropagation();
        setSpotlightOpen(false);
      }
    };

    window.addEventListener("keydown", handleKeyDown, true);

    return () => {
      window.removeEventListener("keydown", handleKeyDown, true);
    };
  }, [spotlightOpen, setSpotlightOpen]);

  useEffect(() => {
    const tauri = (window as any).__TAURI__;
    if (!tauri?.event?.listen) return;

    let cancelled = false;
    let unlistenSpotlight: (() => void) | undefined;

    tauri.event
      .listen("shortcut:spotlight:toggle", () => {
        setSpotlightOpen(!useNolanHudStore.getState().spotlightOpen);
      })
      .then((fn: () => void) => {
        if (cancelled) {
          fn();
        } else {
          unlistenSpotlight = fn;
        }
      })
      .catch(() => {});

    return () => {
      cancelled = true;
      unlistenSpotlight?.();
    };
  }, [setSpotlightOpen]);

  const entries = useMemo(
    () => filterSpotlightEntries(query, projects, capabilities),
    [query, projects, capabilities]
  );

  useEffect(() => {
    setSelectedIndex(0);
  }, [query, spotlightOpen]);

  if (!spotlightOpen) return null;

  const closeAndReset = () => {
    setQuery("");
    setSpotlightOpen(false);
  };

  const executeEntry = async (entry: SpotlightEntry) => {
    if (entry.kind === "a2a" && entry.toAgent && entry.message) {
      await dispatchA2AMessage(entry.toAgent, entry.message, "DELEGATE");
      closeAndReset();
      return;
    }

    if (entry.kind === "agent" && entry.agentId) {
      const parsed = parseSpotlightInput(query);
      setQuery(parsed.kind === "a2a" ? `@${entry.agentId} ${parsed.message}` : `@${entry.agentId} `);
      inputRef.current?.focus();
      return;
    }

    if (entry.kind === "repo" && entry.projectPath) {
      await selectProject(entry.projectPath);
      closeAndReset();
      return;
    }

    if (entry.kind === "protocol" && entry.protocolId) {
      await triggerProtocol(entry.protocolId);
      closeAndReset();
      return;
    }

    if (entry.workspaceTarget) {
      setActiveWorkspace(entry.workspaceTarget);
      closeAndReset();
      return;
    }

    if (entry.actionId === "toggle-drawer") {
      toggleInspector();
      closeAndReset();
      return;
    }

    if (entry.actionId === "emergency-abort") {
      await emergencyAbort();
      closeAndReset();
      return;
    }

    if (entry.commandText) {
      void sendCommand(entry.commandText);
      closeAndReset();
    }
  };

  const handleSubmit = () => {
    const resolution = resolveSpotlightSubmit(query, entries, selectedIndex);
    if (resolution.mode === "entry") {
      void executeEntry(resolution.entry);
      return;
    }
    if (resolution.mode === "a2a") {
      void dispatchA2AMessage(resolution.toAgent, resolution.message, "DELEGATE");
      closeAndReset();
      return;
    }
    if (resolution.mode === "command") {
      void sendCommand(resolution.text);
      closeAndReset();
    }
  };

  const renderEntryIcon = (entry: SpotlightEntry) => {
    if (entry.kind === "a2a") {
      return <Send className="w-3.5 h-3.5 text-[#00E5FF] shrink-0" aria-hidden="true" />;
    }
    if (entry.kind === "agent") {
      return <Bot className="w-3.5 h-3.5 text-[#2563EB] shrink-0" aria-hidden="true" />;
    }
    if (entry.kind === "repo") {
      return <FolderGit2 className="w-3.5 h-3.5 text-[#00E5FF] shrink-0" aria-hidden="true" />;
    }
    if (entry.kind === "protocol") {
      return <Sparkles className="w-3.5 h-3.5 text-[#E2E8F0] shrink-0" aria-hidden="true" />;
    }
    if (entry.actionId === "emergency-abort") {
      return <AlertOctagon className="w-3.5 h-3.5 text-[#FF4D1C] shrink-0" aria-hidden="true" />;
    }
    return <Terminal className="w-3.5 h-3.5 text-[#8492A6] shrink-0" aria-hidden="true" />;
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="N.O.L.A.N. Spotlight command bar"
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          setSpotlightOpen(false);
        }
      }}
      className="fixed inset-0 z-50 flex items-start justify-center pt-24 px-4 bg-[#06080C]/75 backdrop-blur-sm"
    >
      <div className="w-full max-w-2xl nolan-glass-panel rounded-xl shadow-2xl overflow-hidden">
        {/* Input Bar */}
        <div className="flex items-center px-4 py-3 bg-[#0D1117]/90 border-b border-white/10 gap-2">
          <Search className="w-4 h-4 text-[#00E5FF] shrink-0" aria-hidden="true" />
          <input
            ref={inputRef}
            type="text"
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setSelectedIndex((prev) =>
                  entries.length > 0 ? (prev + 1) % entries.length : 0
                );
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setSelectedIndex((prev) =>
                  entries.length > 0 ? (prev - 1 + entries.length) % entries.length : 0
                );
              } else if (e.key === "Enter") {
                e.preventDefault();
                handleSubmit();
              }
            }}
            placeholder="Search protocols, repos, @agent <message>, or run command..."
            aria-label="Spotlight command input"
            className="w-full bg-transparent text-sm text-[#F4F7FB] placeholder-[#8492A6] font-sans focus:outline-none"
          />
          <button
            type="button"
            onClick={() => {
              closeAndReset();
              requestVoiceToggle();
            }}
            className="p-1.5 rounded-md text-[#8492A6] hover:text-[#00E5FF] hover:bg-white/[0.05] transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF]"
            aria-label="Switch to voice command"
            title="Toggle voice listening"
          >
            <Mic className="w-4 h-4" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => setSpotlightOpen(false)}
            className="p-1.5 rounded-md text-[#8492A6] hover:text-[#F4F7FB] hover:bg-white/[0.05] transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF]"
            aria-label="Close Spotlight (Esc)"
            title="Close (Esc)"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        {/* Fuzzy Matches */}
        <div className="p-2.5 max-h-80 overflow-y-auto space-y-1">
          <div className="flex items-center justify-between px-2 py-1 text-[10px] font-mono uppercase tracking-wider text-[#8492A6]">
            <span>
              {query.trim().startsWith("@")
                ? "A2A Peer Dispatch (@agent <message>)"
                : "Commands · Protocols · Repositories · Peers"}
            </span>
            <span>Ctrl+Shift+Space / Ctrl+K</span>
          </div>

          {entries.length === 0 ? (
            <div className="px-3 py-6 text-center text-xs font-mono text-[#8492A6]">
              No matching protocol, repository, or registered peer.
            </div>
          ) : (
            entries.map((entry, idx) => {
              const isSelected = idx === selectedIndex;
              return (
                <button
                  key={entry.id}
                  type="button"
                  onMouseEnter={() => setSelectedIndex(idx)}
                  onClick={() => void executeEntry(entry)}
                  className={`w-full flex items-center justify-between gap-3 px-3 py-2 rounded-lg border text-left transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${
                    isSelected
                      ? "bg-[#2563EB]/20 border-[#00E5FF]/45 text-[#F4F7FB]"
                      : "bg-transparent border-transparent hover:bg-white/[0.04] text-[#F4F7FB]"
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    {renderEntryIcon(entry)}
                    <div className="min-w-0">
                      <div className="text-xs font-sans font-medium text-[#F4F7FB] truncate flex items-center gap-2">
                        <span>{entry.label}</span>
                        {entry.isActiveRepo && (
                          <span className="text-[10px] font-mono text-[#00E5FF]">active</span>
                        )}
                        {entry.kind === "agent" && (
                          <span
                            className={`text-[10px] font-mono ${
                              entry.online ? "text-[#00E5FF]" : "text-[#8492A6]"
                            }`}
                          >
                            {entry.online ? "online" : "offline"}
                          </span>
                        )}
                      </div>
                      <p className="text-[11px] font-mono text-[#8492A6] truncate">
                        {entry.subtitle}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0 text-[10px] font-mono text-[#8492A6]">
                    <span className="uppercase">{entry.kind}</span>
                    {isSelected && <CornerDownLeft className="w-3 h-3 text-[#00E5FF]" aria-hidden="true" />}
                  </div>
                </button>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
