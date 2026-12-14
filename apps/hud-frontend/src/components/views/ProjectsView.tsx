"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useJarvisHudStore, AntigravityProject } from "@/store/hudStore";
import { CodeDiffViewer } from "@/components/CodeDiffViewer";
import {
  FolderGit2,
  GitBranch,
  GitCommit,
  LayoutGrid,
  RotateCcw,
  CheckCircle2,
  AlertCircle,
  Eye,
  ExternalLink,
  Search,
  Sparkles,
  Layers,
  FolderOpen,
  Code2,
  Cpu,
  Terminal,
} from "lucide-react";

export { CodeDiffViewer };

export interface GitDiffResponse {
  success: boolean;
  has_diff: boolean;
  diff_text: string;
  files_changed: string[];
  stats?: {
    additions: number;
    deletions: number;
    total_files: number;
  };
  error?: string;
}

export interface AstContextSliceResult {
  success: boolean;
  symbols: string[];
  compressed_code: string;
  original_length?: number;
  compressed_length?: number;
  compression_ratio_pct?: number;
  error?: string;
}

/**
 * Normalizes POST /api/v1/context/slice payloads and surfaces success:false errors safely.
 */
export function normalizeAstSliceResponse(raw: unknown): {
  result: AstContextSliceResult | null;
  error: string | null;
} {
  if (!raw || typeof raw !== "object") {
    return { result: null, error: "Invalid AST context slice response." };
  }
  const data = raw as Partial<AstContextSliceResult>;
  const normalized: AstContextSliceResult = {
    success: data.success !== false,
    symbols: Array.isArray(data.symbols) ? data.symbols : [],
    compressed_code: typeof data.compressed_code === "string" ? data.compressed_code : "",
    original_length: data.original_length,
    compressed_length: data.compressed_length,
    compression_ratio_pct: data.compression_ratio_pct,
    error: data.error,
  };
  if (data.success === false) {
    return {
      result: normalized,
      error: data.error || "AST context slice failed (syntax or parser error).",
    };
  }
  return { result: normalized, error: null };
}

const DAEMON_BASE = "http://127.0.0.1:8420";

/**
 * Fetches live working tree git diff from the orchestrator daemon.
 */
export async function fetchGitDiff(baseUrl = DAEMON_BASE): Promise<GitDiffResponse> {
  const res = await fetch(`${baseUrl}/api/v1/git/diff`);
  if (!res.ok) {
    return {
      success: false,
      has_diff: false,
      diff_text: "",
      files_changed: [],
      error: `HTTP ${res.status}`,
    };
  }
  return (await res.json()) as GitDiffResponse;
}

/**
 * Reusable hook for requesting AST-compressed context slices from POST /api/v1/context/slice.
 */
export function useAstContextSlice(baseUrl = DAEMON_BASE) {
  const [sliceResult, setSliceResult] = useState<AstContextSliceResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const requestSlice = useCallback(
    async (params: {
      code: string;
      language: "python" | "typescript";
      targetSymbols?: string[];
    }) => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetch(`${baseUrl}/api/v1/context/slice`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            code: params.code,
            language: params.language,
            target_symbols:
              params.targetSymbols && params.targetSymbols.length > 0
                ? params.targetSymbols
                : undefined,
          }),
        });
        if (!res.ok) {
          throw new Error(`AST slice failed with HTTP ${res.status}`);
        }
        const raw = await res.json();
        const { result, error: payloadError } = normalizeAstSliceResponse(raw);
        if (payloadError) {
          setError(payloadError);
        }
        setSliceResult(result);
        return result;
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        setError(msg);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [baseUrl]
  );

  return { sliceResult, loading, error, requestSlice };
}

export function ProjectsView() {
  const {
    projects,
    activeProject,
    selectProject,
    openProjectInEditor,
    fetchProjects,
    workspaceTree,
    openFilePreview,
  } = useJarvisHudStore();

  const [searchQuery, setSearchQuery] = useState("");
  const [activeTab, setActiveTab] = useState<"projects" | "tree" | "diff">("projects");
  const [diffData, setDiffData] = useState<GitDiffResponse | null>(null);
  const [revertStatus, setRevertStatus] = useState<string | null>(null);
  const [isSwitching, setIsSwitching] = useState(false);

  useEffect(() => {
    fetchProjects();
    fetchGitDiff()
      .then((data) => setDiffData(data))
      .catch((e) => console.error("Failed to fetch git diff:", e));
  }, [fetchProjects]);

  const filteredProjects = useMemo(() => {
    if (!searchQuery.trim()) return projects;
    const q = searchQuery.toLowerCase();
    return projects.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        p.tech_stack_display.toLowerCase().includes(q) ||
        p.description.toLowerCase().includes(q)
    );
  }, [projects, searchQuery]);

  const handleSelectProject = async (p: AntigravityProject) => {
    setIsSwitching(true);
    await selectProject(p.path);
    setIsSwitching(false);
  };

  const handleTileGlaze = async () => {
    try {
      await fetch("http://127.0.0.1:8420/api/v1/glazewm/tile", { method: "POST" });
    } catch (e) {
      console.error("GlazeWM IPC error:", e);
    }
  };

  const handleRevert = async () => {
    try {
      const res = await fetch("http://127.0.0.1:8420/api/v1/git/revert", { method: "POST" });
      if (res.ok) {
        setRevertStatus("Working tree restored ✓");
        setTimeout(() => setRevertStatus(null), 3000);
      }
    } catch (e) {
      console.error("Revert error:", e);
    }
  };

  const current = activeProject || projects[0];

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-16 font-sans select-none">
      {/* Top Project Summary Banner */}
      <div className="nolan-brutal-card p-6 bg-[#0D1117] flex flex-col lg:flex-row items-start lg:items-center justify-between gap-4 min-w-0 max-w-full">
        <div className="min-w-0 max-w-full">
          <div className="flex items-center gap-2 mb-1.5 flex-wrap">
            <span className="text-[11px] font-medium text-neutral-400">
              Active Project
            </span>
            {current && (
              <span className="text-xs font-mono text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/30 flex items-center gap-1">
                <GitBranch className="w-3.5 h-3.5" /> {current.branch}
              </span>
            )}
            {current?.is_dirty && (
              <span className="text-[10px] font-mono text-amber-300 bg-amber-500/15 px-2 py-0.5 rounded border border-amber-500/30">
                Modified
              </span>
            )}
          </div>
          <h1 className="text-xl font-bold text-white tracking-tight">
            {current?.name || "CustomJarvisConnector"}
          </h1>
          <p className="text-xs font-mono text-neutral-400 mt-1 truncate max-w-full">
            {current?.path || "c:\\Users\\hares\\OneDrive\\Desktop\\CS_Projects\\CustomJarvisConnector"}
          </p>
          {current?.description && (
            <p className="text-xs text-neutral-300 font-sans mt-2 max-w-3xl">
              {current.description}
            </p>
          )}
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-2.5 flex-wrap">
          {current && (
            <button
              onClick={() => openProjectInEditor(current.path)}
              className="px-3.5 py-2 rounded bg-[#00E5FF] hover:bg-[#00E5FF]/90 text-neutral-950 font-sans font-semibold text-xs flex items-center gap-1.5 transition-colors"
              title="Open project folder"
            >
              <FolderOpen className="w-3.5 h-3.5" />
              <span>Open Folder</span>
            </button>
          )}

          <button
            onClick={handleTileGlaze}
            className="px-3 py-2 rounded bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-sans text-neutral-200 transition-colors flex items-center gap-1.5 cursor-pointer"
            title="Tile workspace windows"
          >
            <LayoutGrid className="w-3.5 h-3.5 text-neutral-400" />
            <span>Tile (65/35)</span>
          </button>

          <button
            onClick={handleRevert}
            className="px-3 py-2 rounded bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-sans text-amber-400 transition-colors flex items-center gap-1.5 cursor-pointer"
            title="Discard uncommitted working tree changes"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>{revertStatus || "Revert"}</span>
          </button>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div className="flex items-center justify-between border-b border-white/10 pb-2 gap-4 flex-wrap">
        <div className="flex gap-2 flex-wrap max-w-full">
          <button
            onClick={() => setActiveTab("projects")}
            className={`px-3.5 py-1.5 rounded-t font-mono text-xs font-bold transition-colors duration-150 motion-reduce:transition-none border border-b-0 cursor-pointer ${
              activeTab === "projects"
                ? "bg-[#0D1117] text-[#00E5FF] border-white/15"
                : "border-transparent text-neutral-400 hover:text-white"
            }`}
          >
            ANTIGRAVITY WORKSPACES ({projects.length})
          </button>
          <button
            onClick={() => setActiveTab("tree")}
            className={`px-3.5 py-1.5 rounded-t font-mono text-xs font-bold transition-colors duration-150 motion-reduce:transition-none border border-b-0 cursor-pointer ${
              activeTab === "tree"
                ? "bg-[#0D1117] text-[#00E5FF] border-white/15"
                : "border-transparent text-neutral-400 hover:text-white"
            }`}
          >
            ACTIVE FILES EXPLORER
          </button>
          <button
            onClick={() => setActiveTab("diff")}
            className={`px-3.5 py-1.5 rounded-t font-mono text-xs font-bold transition-colors duration-150 motion-reduce:transition-none border border-b-0 cursor-pointer ${
              activeTab === "diff"
                ? "bg-[#0D1117] text-[#00E5FF] border-white/15"
                : "border-transparent text-neutral-400 hover:text-white"
            }`}
          >
            GIT DIFF & CHANGES
          </button>
        </div>

        {/* Real-time Search Box */}
        {activeTab === "projects" && (
          <div className="relative w-64">
            <Search className="w-3.5 h-3.5 text-neutral-500 absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search workspaces..."
              className="w-full bg-[#0A0E15] border border-white/10 rounded px-2.5 pl-8 py-1 text-xs font-mono text-white placeholder-neutral-500 focus:outline-none focus:border-[#00E5FF]"
            />
          </div>
        )}
      </div>

      {/* TAB 1: ALL REAL ANTIGRAVITY PROJECTS */}
      {activeTab === "projects" && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredProjects.map((proj) => {
            const isCurrent = proj.is_active || (activeProject && activeProject.path === proj.path);

            return (
              <div
                key={proj.id}
                onClick={() => handleSelectProject(proj)}
                className={`p-4 rounded nolan-brutal-card cursor-pointer transition-colors duration-150 motion-reduce:transition-none flex flex-col justify-between gap-3 ${
                  isCurrent
                    ? "border-[#00E5FF] bg-[#0E1522]"
                    : "hover:border-[#00E5FF]/40"
                }`}
              >
                <div>
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <FolderGit2 className={`w-4 h-4 shrink-0 ${isCurrent ? "text-[#00E5FF]" : "text-neutral-400"}`} />
                      <h3 className="font-display font-extrabold text-sm text-neutral-100 truncate">
                        {proj.name}
                      </h3>
                    </div>

                    {isCurrent ? (
                      <span className="nolan-brutal-badge text-[9px] font-mono px-1.5 py-0.2 uppercase shrink-0">
                        ACTIVE
                      </span>
                    ) : proj.is_dirty ? (
                      <span className="text-[9px] font-mono px-1.5 py-0.2 rounded bg-amber-500/20 text-amber-400 border border-amber-500/30 font-bold shrink-0">
                        MODIFIED
                      </span>
                    ) : null}
                  </div>

                  <p className="text-xs text-neutral-400 font-sans line-clamp-2 mb-2">
                    {proj.description}
                  </p>
                </div>

                <div className="pt-2 border-t border-white/10 flex items-center justify-between text-[11px] font-mono text-neutral-400">
                  <span className="text-[#00E5FF] font-semibold truncate max-w-[150px]">
                    {proj.tech_stack_display}
                  </span>
                  <span className="flex items-center gap-1 text-neutral-300">
                    <GitBranch className="w-3 h-3 text-neutral-500" />
                    <span>{proj.branch}</span>
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* TAB 2: ACTIVE REPO FILE EXPLORER */}
      {activeTab === "tree" && (
        <div className="nolan-brutal-card p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-white/10 pb-3">
            <div>
              <h3 className="font-display font-extrabold text-sm text-white">
                EXPLORER // {current?.name || "Active Workspace"}
              </h3>
              <p className="text-xs text-neutral-400 font-mono mt-0.5">
                Browse directories, inspect files, and review module architecture
              </p>
            </div>
            <button
              onClick={() => openProjectInEditor(current?.path || "")}
              className="text-xs font-mono text-[#00E5FF] hover:underline flex items-center gap-1 font-bold"
            >
              <span>OPEN FOLDER</span>
              <ExternalLink className="w-3 h-3" />
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-4 rounded bg-[#0A0E15] border border-white/10 space-y-2">
              <span className="text-xs font-mono text-[#00E5FF] font-bold">apps/hud-frontend</span>
              <p className="text-xs text-neutral-300">
                Next.js 15 App Router, React 19, Tailwind CSS, Tactical Spatial Brutalism command center.
              </p>
              <button
                onClick={() => openFilePreview("apps/hud-frontend/src/app/page.tsx")}
                className="text-xs font-mono text-[#00E5FF] hover:underline flex items-center gap-1 pt-1 font-bold"
              >
                <span>Inspect page.tsx</span> <Eye className="w-3 h-3" />
              </button>
            </div>

            <div className="p-4 rounded bg-[#0A0E15] border border-white/10 space-y-2">
              <span className="text-xs font-mono text-emerald-400 font-bold">services/orchestrator-daemon</span>
              <p className="text-xs text-neutral-300">
                FastAPI Python 3.12+ daemon on Port 8420 with connector adapters, DPAPI keyring, and MCP hub.
              </p>
              <button
                onClick={() => openFilePreview("services/orchestrator-daemon/main.py")}
                className="text-xs font-mono text-[#00E5FF] hover:underline flex items-center gap-1 pt-1 font-bold"
              >
                <span>Inspect main.py</span> <Eye className="w-3 h-3" />
              </button>
            </div>

            <div className="p-4 rounded bg-[#0A0E15] border border-white/10 space-y-2">
              <span className="text-xs font-mono text-amber-400 font-bold">packages/contracts</span>
              <p className="text-xs text-neutral-300">
                Connector contracts, abstract ConnectorAdapter base class, and cross-platform schemas.
              </p>
              <button
                onClick={() => openFilePreview("packages/contracts/python/contracts/connector_contracts.py")}
                className="text-xs font-mono text-[#00E5FF] hover:underline flex items-center gap-1 pt-1 font-bold"
              >
                <span>Inspect connector_contracts.py</span> <Eye className="w-3 h-3" />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: GIT DIFFS */}
      {activeTab === "diff" && (
        <div className="nolan-brutal-card p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-white/10 pb-3">
            <div>
              <h3 className="font-display font-extrabold text-sm text-white">
                GIT DIFF // {current?.name}
              </h3>
              <p className="text-xs text-neutral-400 font-mono mt-0.5">
                Live working tree modifications against HEAD
              </p>
            </div>
            <span className="text-xs font-mono text-neutral-400">
              {diffData?.has_diff ? "Modified files detected" : "Working tree clean ✓"}
            </span>
          </div>

          {diffData?.has_diff ? (
            <CodeDiffViewer
              diffText={diffData.diff_text}
              fileName={diffData.files_changed?.join(", ") || current?.name || "Working Tree"}
            />
          ) : (
            <div className="p-12 text-center text-neutral-500 font-mono text-xs rounded bg-[#0A0E15] border border-white/5">
              All files match HEAD. Working tree clean.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
