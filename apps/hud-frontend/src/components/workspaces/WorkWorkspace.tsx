"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Code2,
  FolderGit2,
  GitBranch,
  GraduationCap,
  Layers,
  RefreshCw,
  Scissors,
} from "lucide-react";
import { AntigravityProject, useNolanHudStore, WorkSubTab } from "@/store/hudStore";
import {
  CodeDiffViewer,
  fetchGitDiff,
  GitDiffResponse,
  ProjectsView,
  useAstContextSlice,
} from "@/components/views/ProjectsView";
import { StudyView } from "@/components/views/StudyView";

const WORK_TABS: { id: WorkSubTab; label: string; icon: React.ElementType }[] = [
  { id: "repos", label: "Repos", icon: FolderGit2 },
  { id: "diff", label: "Diff & AST", icon: Code2 },
  { id: "study", label: "Study", icon: GraduationCap },
];

const FEATURED_REPOS = ["Apexis", "Philocracy", "OSU Tamil Sangam", "AetherGate"];

const DEFAULT_AST_SAMPLE_PY = `import asyncio
from typing import List, Dict

class ContextRouter:
    """Routes context slices across local and cloud tiers."""
    def __init__(self, budget: int = 8000):
        self.budget = budget

    async def dispatch_slice(self, symbols: List[str]) -> Dict[str, int]:
        return {"budget": self.budget, "count": len(symbols)}

def helper_unused(x: int) -> int:
    return x * 2
`;

interface RepoPill {
  key: string;
  label: string;
  project?: AntigravityProject;
}

export function WorkWorkspace() {
  const subTab = useNolanHudStore((s) => s.workspaceSubTabs.work);
  const setActiveWorkspace = useNolanHudStore((s) => s.setActiveWorkspace);
  const projects = useNolanHudStore((s) => s.projects);
  const activeProject = useNolanHudStore((s) => s.activeProject);
  const fetchProjects = useNolanHudStore((s) => s.fetchProjects);
  const selectProject = useNolanHudStore((s) => s.selectProject);
  const activeFilePreview = useNolanHudStore((s) => s.activeFilePreview);

  const [selectedPresetName, setSelectedPresetName] = useState<string | null>(null);
  const [diffData, setDiffData] = useState<GitDiffResponse | null>(null);
  const [diffLoading, setDiffLoading] = useState(false);

  // AST Context Slice Preview state
  const [astLanguage, setAstLanguage] = useState<"python" | "typescript">("python");
  const [astSymbolsInput, setAstSymbolsInput] = useState("ContextRouter");
  const [astSourceCode, setAstSourceCode] = useState(DEFAULT_AST_SAMPLE_PY);
  const { sliceResult, loading: astLoading, error: astError, requestSlice } = useAstContextSlice();

  const loadDiff = async () => {
    setDiffLoading(true);
    try {
      const data = await fetchGitDiff();
      setDiffData(data);
    } catch {
      setDiffData({
        success: false,
        has_diff: false,
        diff_text: "",
        files_changed: [],
        error: "Unable to reach orchestrator daemon on port 8420.",
      });
    } finally {
      setDiffLoading(false);
    }
  };

  useEffect(() => {
    void fetchProjects();
    void loadDiff();
  }, [fetchProjects]);

  const repoPills = useMemo<RepoPill[]>(() => {
    const byLowerName = new Map<string, AntigravityProject>();
    for (const p of projects) {
      byLowerName.set(p.name.toLowerCase(), p);
    }

    const pills: RepoPill[] = [];
    const seenKeys = new Set<string>();

    for (const name of FEATURED_REPOS) {
      const matched = byLowerName.get(name.toLowerCase());
      const key = matched ? matched.id : `preset:${name.toLowerCase()}`;
      seenKeys.add(name.toLowerCase());
      pills.push({ key, label: matched?.name || name, project: matched });
    }

    for (const proj of projects) {
      if (!seenKeys.has(proj.name.toLowerCase())) {
        seenKeys.add(proj.name.toLowerCase());
        pills.push({ key: proj.id, label: proj.name, project: proj });
      }
    }

    return pills;
  }, [projects]);

  const handleSelectPill = async (pill: RepoPill) => {
    if (pill.project) {
      setSelectedPresetName(null);
      await selectProject(pill.project.path);
      await loadDiff();
    } else {
      setSelectedPresetName(pill.label);
    }
  };

  const handleLoadActiveFile = () => {
    if (!activeFilePreview) return;
    setAstSourceCode(activeFilePreview.content);
    const ext = (activeFilePreview.extension || "").toLowerCase();
    setAstLanguage(ext === ".py" || activeFilePreview.language === "python" ? "python" : "typescript");
    setAstSymbolsInput("");
  };

  const handleRunAstSlice = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!astSourceCode.trim()) return;
    const symbols = astSymbolsInput
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    await requestSlice({
      code: astSourceCode,
      language: astLanguage,
      targetSymbols: symbols,
    });
  };

  return (
    <div className="space-y-4 min-h-full">
      {/* Slim Work Sub-Tabs + Context-Aware Repo Switcher */}
      <div className="nolan-glass-panel rounded-xl p-3 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-2.5">
          <div role="tablist" aria-label="Work views" className="flex items-center gap-1.5 flex-wrap">
            {WORK_TABS.map((tab) => {
              const Icon = tab.icon;
              const isActive = subTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  onClick={() => setActiveWorkspace("work", tab.id)}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-mono transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${
                    isActive
                      ? "bg-[#2563EB]/25 border border-[#00E5FF]/50 text-[#F4F7FB] font-semibold"
                      : "border border-white/10 bg-[#0D1117] text-[#8492A6] hover:text-[#F4F7FB] hover:border-white/20"
                  }`}
                >
                  <Icon
                    className={`w-3.5 h-3.5 ${isActive ? "text-[#00E5FF]" : "text-[#8492A6]"}`}
                    aria-hidden="true"
                  />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </div>

          {activeProject && (
            <div className="flex flex-wrap items-center gap-2 min-w-0 max-w-full text-[11px] font-mono text-[#8492A6]">
              <GitBranch className="w-3.5 h-3.5 text-[#00E5FF] shrink-0" aria-hidden="true" />
              <span className="text-[#F4F7FB] truncate">{activeProject.name}</span>
              <span className="text-[#00E5FF] truncate">{activeProject.branch}</span>
              {activeProject.is_dirty && (
                <span className="text-[#FF4D1C] shrink-0">modified</span>
              )}
            </div>
          )}
        </div>

        {/* Context-Aware Repo Switcher Pills */}
        <div className="flex items-center gap-1.5 flex-wrap" aria-label="Repository context switcher">
          <span className="text-[10px] font-mono uppercase tracking-wider text-[#8492A6] mr-1">
            Context:
          </span>
          {repoPills.map((pill) => {
            const isSelected = pill.project
              ? !selectedPresetName &&
                (pill.project.is_active || activeProject?.path === pill.project.path)
              : selectedPresetName === pill.label;

            return (
              <button
                key={pill.key}
                type="button"
                onClick={() => void handleSelectPill(pill)}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-[11px] font-mono border max-w-full min-w-0 transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${
                  isSelected
                    ? "bg-[#00E5FF]/15 border-[#00E5FF]/50 text-[#00E5FF] font-semibold"
                    : "bg-[#121721] border-white/10 text-[#8492A6] hover:text-[#F4F7FB] hover:border-white/20"
                }`}
              >
                <span className="truncate">{pill.label}</span>
                {pill.project?.branch && (
                  <span className="text-[10px] opacity-75 truncate">/{pill.project.branch}</span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Sub-Tab Content */}
      {subTab === "study" ? (
        <StudyView />
      ) : subTab === "diff" ? (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
          {/* Left: Inline Git Diff Viewer */}
          <section
            aria-label="Working tree git diff"
            className="xl:col-span-7 nolan-glass-panel rounded-xl p-4 space-y-3"
          >
            <div className="flex items-center justify-between gap-2 border-b border-white/10 pb-2.5">
              <div>
                <h2 className="font-mono text-xs uppercase tracking-wider text-[#F4F7FB] font-semibold">
                  Working Tree Diff · {selectedPresetName || activeProject?.name || "Active Repo"}
                </h2>
                <p className="text-[11px] font-mono text-[#8492A6]">
                  {diffData?.has_diff
                    ? `${diffData.files_changed.length} file(s) changed`
                    : "HEAD clean"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => void loadDiff()}
                disabled={diffLoading}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#121721] border border-white/10 hover:border-[#00E5FF]/50 text-[11px] font-mono text-[#F4F7FB] transition-colors duration-150 motion-reduce:transition-none cursor-pointer"
              >
                <RefreshCw
                  className={`w-3 h-3 text-[#00E5FF] ${
                    diffLoading ? "animate-spin motion-reduce:animate-none" : ""
                  }`}
                  aria-hidden="true"
                />
                <span>Refresh Diff</span>
              </button>
            </div>

            {diffData?.error && (
              <div className="px-3 py-2 rounded border border-[#FF4D1C]/50 bg-[#FF4D1C]/10 text-xs font-mono text-[#FF4D1C]">
                {diffData.error}
              </div>
            )}

            {diffData?.has_diff ? (
              <CodeDiffViewer
                diffText={diffData.diff_text}
                fileName={diffData.files_changed.join(", ") || "Working Tree"}
              />
            ) : (
              <div className="py-10 text-center rounded-lg bg-[#0D1117]/80 border border-white/10 text-xs font-mono text-[#8492A6]">
                Working tree matches HEAD. No uncommitted diffs detected.
              </div>
            )}
          </section>

          {/* Right: AST Context Slice Preview */}
          <section
            aria-label="AST context slice preview"
            className="xl:col-span-5 nolan-glass-panel rounded-xl p-4 space-y-3"
          >
            <div className="flex items-center justify-between gap-2 border-b border-white/10 pb-2.5">
              <div className="flex items-center gap-2">
                <Scissors className="w-4 h-4 text-[#00E5FF]" aria-hidden="true" />
                <h2 className="font-mono text-xs uppercase tracking-wider text-[#F4F7FB] font-semibold">
                  AST Context Slice Preview
                </h2>
              </div>

              {activeFilePreview && (
                <button
                  type="button"
                  onClick={handleLoadActiveFile}
                  className="px-2 py-1 rounded bg-[#121721] border border-white/10 hover:border-[#00E5FF]/50 text-[11px] font-mono text-[#00E5FF] cursor-pointer transition-colors duration-150 motion-reduce:transition-none"
                >
                  Load {activeFilePreview.name}
                </button>
              )}
            </div>

            <form onSubmit={(e) => void handleRunAstSlice(e)} className="space-y-2.5">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <label className="block space-y-1">
                  <span className="text-[10px] font-mono uppercase text-[#8492A6]">Language</span>
                  <select
                    value={astLanguage}
                    onChange={(e) =>
                      setAstLanguage(e.target.value === "typescript" ? "typescript" : "python")
                    }
                    className="w-full px-2.5 py-1.5 rounded bg-[#0D1117] border border-white/10 text-xs font-mono text-[#F4F7FB] focus:outline-none focus:border-[#00E5FF]"
                  >
                    <option value="python">python</option>
                    <option value="typescript">typescript</option>
                  </select>
                </label>

                <label className="block space-y-1">
                  <span className="text-[10px] font-mono uppercase text-[#8492A6]">
                    Target Symbols (optional)
                  </span>
                  <input
                    type="text"
                    value={astSymbolsInput}
                    onChange={(e) => setAstSymbolsInput(e.target.value)}
                    placeholder="e.g. ContextRouter, slice_python"
                    className="w-full px-2.5 py-1.5 rounded bg-[#0D1117] border border-white/10 text-xs font-mono text-[#F4F7FB] placeholder-[#8492A6]/60 focus:outline-none focus:border-[#00E5FF]"
                  />
                </label>
              </div>

              <label className="block space-y-1">
                <span className="text-[10px] font-mono uppercase text-[#8492A6]">Source Input</span>
                <textarea
                  value={astSourceCode}
                  onChange={(e) => setAstSourceCode(e.target.value)}
                  rows={6}
                  className="w-full p-2.5 rounded bg-[#06080C] border border-white/10 text-[11px] font-mono text-[#F4F7FB] focus:outline-none focus:border-[#00E5FF]"
                />
              </label>

              <button
                type="submit"
                disabled={astLoading}
                className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded bg-[#2563EB] hover:bg-[#2563EB]/90 text-xs font-mono font-semibold text-[#F4F7FB] transition-colors duration-150 motion-reduce:transition-none cursor-pointer disabled:opacity-60"
              >
                <Layers className="w-3.5 h-3.5" aria-hidden="true" />
                <span>{astLoading ? "Slicing AST..." : "Preview AST Slice"}</span>
              </button>
            </form>

            {astError && (
              <div className="px-3 py-2 rounded border border-[#FF4D1C]/50 bg-[#FF4D1C]/10 text-xs font-mono text-[#FF4D1C]">
                {astError}
              </div>
            )}

            {sliceResult && (
              <div className="space-y-2 pt-2 border-t border-white/10">
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
                  <span className="text-[#00E5FF]">
                    Symbols:{" "}
                    {(sliceResult.symbols ?? []).length > 0
                      ? (sliceResult.symbols ?? []).join(", ")
                      : "none"}
                  </span>
                  {typeof sliceResult.compression_ratio_pct === "number" && (
                    <span className="text-emerald-300">
                      -{sliceResult.compression_ratio_pct}% ({sliceResult.compressed_length ?? 0}/
                      {sliceResult.original_length ?? 0} chars)
                    </span>
                  )}
                </div>

                <pre className="p-3 rounded bg-[#06080C] border border-white/10 text-[11px] font-mono text-[#F4F7FB] overflow-x-auto max-h-60 whitespace-pre-wrap">
                  {sliceResult.compressed_code || "// Empty AST slice"}
                </pre>
              </div>
            )}
          </section>
        </div>
      ) : (
        <ProjectsView />
      )}
    </div>
  );
}
