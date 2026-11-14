"use client";

import React, { useEffect, useState, useMemo } from "react";
import { useJarvisHudStore, WorkspaceTreeNode, ArtifactItem, DagHistoryItem, AcademicCourseItem, SmartHomeZoneItem } from "@/store/hudStore";
import {
  Folder,
  FolderOpen,
  FileCode2,
  FileText,
  FileJson,
  File,
  ChevronRight,
  ChevronDown,
  GitBranch,
  GraduationCap,
  Home,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  X,
  RotateCw,
  CheckCircle2,
  Clock,
  Sparkles,
  Eye,
  Sliders,
  Terminal,
  Layers,
  BookOpen,
  Check,
  Shield,
  Laptop,
  Film,
  Moon,
  Sun,
  Flame,
} from "lucide-react";

export function AntigravityWorkspaceSidebar() {
  const {
    sidebarOpen,
    toggleSidebar,
    setSidebarOpen,
    sidebarTab,
    setSidebarTab,
    sidebarSearch,
    setSidebarSearch,
    workspaceTree,
    fetchWorkspaceTree,
    expandedFolders,
    toggleFolder,
    openFilePreview,
    artifactsList,
    fetchArtifactsList,
    taskHistory,
    fetchTaskHistory,
    selectDagFromHistory,
    currentDag,
    academicCourses,
    fetchAcademicCourses,
    smartHomeZones,
    fetchSmartHomeZones,
    updateLighting,
    lighting,
    mcpServers,
    fetchMcpServers,
    sendCommand,
    triggerProtocol,
  } = useJarvisHudStore();

  const [isRefreshing, setIsRefreshing] = useState(false);

  // Initial data ingestion
  useEffect(() => {
    fetchWorkspaceTree();
    fetchArtifactsList();
    fetchTaskHistory();
    fetchAcademicCourses();
    fetchSmartHomeZones();
    fetchMcpServers();
  }, [
    fetchWorkspaceTree,
    fetchArtifactsList,
    fetchTaskHistory,
    fetchAcademicCourses,
    fetchSmartHomeZones,
    fetchMcpServers,
  ]);

  // Global Ctrl+B hotkey listener
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") {
        e.preventDefault();
        toggleSidebar();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [toggleSidebar]);

  const handleRefresh = async () => {
    setIsRefreshing(true);
    await Promise.all([
      fetchWorkspaceTree(),
      fetchArtifactsList(),
      fetchTaskHistory(),
      fetchAcademicCourses(),
      fetchSmartHomeZones(),
      fetchMcpServers(),
    ]);
    setTimeout(() => setIsRefreshing(false), 500);
  };

  // Helper: File icon determination
  const getFileIcon = (ext?: string) => {
    switch (ext) {
      case ".ts":
      case ".tsx":
        return <FileCode2 className="w-3.5 h-3.5 text-jarvis-cyan shrink-0" />;
      case ".py":
        return <FileCode2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />;
      case ".json":
      case ".yaml":
      case ".yml":
        return <FileJson className="w-3.5 h-3.5 text-jarvis-gold shrink-0" />;
      case ".md":
      case ".markdown":
        return <FileText className="w-3.5 h-3.5 text-sky-400 shrink-0" />;
      case ".ps1":
      case ".sh":
        return <Terminal className="w-3.5 h-3.5 text-amber-400 shrink-0" />;
      default:
        return <File className="w-3.5 h-3.5 text-neutral-400 shrink-0" />;
    }
  };

  // Helper: Render Git status badge
  const renderGitStatusBadge = (status?: "M" | "U" | "A") => {
    if (!status) return null;
    switch (status) {
      case "M":
        return (
          <span className="text-[10px] font-mono px-1 py-0.2 rounded bg-amber-500/15 text-amber-400 border border-amber-500/30" title="Modified">
            M
          </span>
        );
      case "U":
        return (
          <span className="text-[10px] font-mono px-1 py-0.2 rounded bg-jarvis-cyan/15 text-jarvis-cyan border border-jarvis-cyan/30" title="Untracked">
            U
          </span>
        );
      case "A":
        return (
          <span className="text-[10px] font-mono px-1 py-0.2 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/30" title="Staged">
            A
          </span>
        );
      default:
        return null;
    }
  };

  // Recursive Tree Item Renderer
  const renderTreeNode = (node: WorkspaceTreeNode, depth: number = 0) => {
    const isDir = node.type === "directory";
    const isExpanded = isDir && (expandedFolders[node.path] ?? false);

    // Filter check against sidebarSearch
    if (sidebarSearch.trim()) {
      const q = sidebarSearch.toLowerCase();
      const matchesSelf = node.name.toLowerCase().includes(q);
      const matchesChild = isDir && JSON.stringify(node.children || []).toLowerCase().includes(q);
      if (!matchesSelf && !matchesChild) return null;
    }

    if (isDir) {
      return (
        <div key={node.path || node.name} className="select-none">
          <div
            onClick={() => toggleFolder(node.path)}
            style={{ paddingLeft: `${depth * 12 + 6}px` }}
            className="flex items-center gap-1.5 py-1 px-1.5 rounded-md hover:bg-jarvis-surface/60 cursor-pointer text-xs font-mono text-neutral-300 group transition-colors"
          >
            <span className="text-neutral-500 group-hover:text-neutral-300">
              {isExpanded ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
            </span>
            {isExpanded ? (
              <FolderOpen className="w-3.5 h-3.5 text-jarvis-cyan/80 shrink-0" />
            ) : (
              <Folder className="w-3.5 h-3.5 text-neutral-400 shrink-0" />
            )}
            <span className="truncate group-hover:text-neutral-100 font-medium">{node.name}</span>
            {node.children && node.children.length > 0 && (
              <span className="text-[10px] text-neutral-500 ml-auto font-mono">
                {node.children.length}
              </span>
            )}
          </div>

          {isExpanded && node.children && (
            <div className="relative">
              {/* Subtle hierarchical tree vertical guide line */}
              <div
                className="absolute top-0 bottom-0 w-px bg-jarvis-border/40"
                style={{ left: `${depth * 12 + 12}px` }}
              />
              {node.children.map((child) => renderTreeNode(child, depth + 1))}
            </div>
          )}
        </div>
      );
    }

    // File Node
    return (
      <div
        key={node.path}
        onClick={() => openFilePreview(node.path)}
        style={{ paddingLeft: `${depth * 12 + 18}px` }}
        className="flex items-center justify-between py-1 px-1.5 rounded-md hover:bg-jarvis-surface/80 cursor-pointer text-xs font-mono text-neutral-300 group transition-colors"
        title={`${node.path} (${(node.size_bytes ? node.size_bytes / 1024 : 0).toFixed(1)} KB)`}
      >
        <div className="flex items-center gap-2 truncate min-w-0">
          {getFileIcon(node.extension)}
          <span className="truncate group-hover:text-neutral-100">{node.name}</span>
        </div>
        <div className="flex items-center gap-1.5 shrink-0 ml-2">
          {renderGitStatusBadge(node.git_status)}
          <span className="text-[10px] text-neutral-500 hidden group-hover:inline">
            {node.size_bytes ? `${(node.size_bytes / 1024).toFixed(0)}k` : ""}
          </span>
          <Eye className="w-3 h-3 text-neutral-500 group-hover:text-jarvis-cyan opacity-0 group-hover:opacity-100 transition-opacity" />
        </div>
      </div>
    );
  };

  // Filtered lists for search
  const filteredArtifacts = useMemo(() => {
    if (!sidebarSearch.trim()) return artifactsList;
    const q = sidebarSearch.toLowerCase();
    return artifactsList.filter(
      (a) => a.title.toLowerCase().includes(q) || a.description.toLowerCase().includes(q) || a.category.toLowerCase().includes(q)
    );
  }, [artifactsList, sidebarSearch]);

  const filteredTasks = useMemo(() => {
    if (!sidebarSearch.trim()) return taskHistory;
    const q = sidebarSearch.toLowerCase();
    return taskHistory.filter(
      (t) => t.prompt.toLowerCase().includes(q) || t.status.toLowerCase().includes(q)
    );
  }, [taskHistory, sidebarSearch]);

  // Tab Icon Button Component
  const TabButton = ({
    tab,
    icon: Icon,
    label,
    count,
  }: {
    tab: "files" | "tasks" | "artifacts" | "academic" | "zones" | "mcps";
    icon: React.ElementType;
    label: string;
    count?: number;
  }) => {
    const isActive = sidebarTab === tab;
    return (
      <button
        onClick={() => {
          setSidebarTab(tab);
          if (!sidebarOpen) setSidebarOpen(true);
        }}
        className={`relative flex items-center justify-center p-2 rounded-lg transition-all ${
          isActive
            ? "bg-jarvis-cyan/15 text-jarvis-cyan border border-jarvis-cyan/40 shadow-[0_0_10px_rgba(56,189,248,0.2)]"
            : "text-neutral-400 hover:text-neutral-200 hover:bg-jarvis-surface/60"
        }`}
        title={label}
      >
        <Icon className="w-4 h-4" />
        {count !== undefined && count > 0 && (
          <span className="absolute -top-1 -right-1 px-1 min-w-[14px] h-[14px] flex items-center justify-center text-[9px] font-mono font-bold rounded-full bg-jarvis-cyan text-neutral-950">
            {count}
          </span>
        )}
      </button>
    );
  };

  return (
    <aside
      className={`transition-all duration-300 ease-in-out flex shrink-0 rounded-xl bg-jarvis-panel/75 border border-jarvis-border/70 backdrop-blur-md overflow-hidden select-none ${
        sidebarOpen ? "w-80" : "w-14"
      }`}
    >
      {/* Slim Activity Strip (Always visible) */}
      <div className="w-14 py-3 flex flex-col items-center justify-between border-r border-jarvis-border/40 bg-jarvis-surface/60 shrink-0">
        <div className="flex flex-col items-center gap-2.5">
          <button
            onClick={toggleSidebar}
            className="p-2 rounded-lg hover:bg-jarvis-card text-neutral-400 hover:text-jarvis-cyan border border-transparent hover:border-jarvis-border transition-colors"
            title={sidebarOpen ? "Collapse Sidebar (Ctrl+B)" : "Expand Sidebar (Ctrl+B)"}
          >
            {sidebarOpen ? <PanelLeftClose className="w-4 h-4" /> : <PanelLeftOpen className="w-4 h-4" />}
          </button>

          <div className="w-6 h-px bg-jarvis-border/50 my-1" />

          <TabButton tab="files" icon={Folder} label="Files & Explorer" />
          <TabButton tab="tasks" icon={GitBranch} label="Task DAG History" count={taskHistory.length} />
          <TabButton tab="artifacts" icon={Layers} label="Artifacts & Knowledge Vault" count={artifactsList.length} />
          <TabButton tab="academic" icon={GraduationCap} label="Canvas Academic Hub" count={academicCourses.length} />
          <TabButton tab="zones" icon={Home} label="Smart Home & Ecosystem Zones" />
          <TabButton tab="mcps" icon={Network} label="MCP Bridge Registry" count={mcpServers.length || 11} />
        </div>

        {/* Bottom Git Status Indicator */}
        <div className="flex flex-col items-center gap-1 text-[10px] font-mono text-neutral-500">
          <GitBranch className="w-3.5 h-3.5 text-emerald-400" />
          <span className="text-[9px]">master</span>
        </div>
      </div>

      {/* Expanded Content Drawer */}
      {sidebarOpen && (
        <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
          {/* Header Bar */}
          <div className="p-3 border-b border-jarvis-border/50 bg-jarvis-surface/40 flex items-center justify-between">
            <div className="flex items-center gap-2 min-w-0">
              <span className="font-mono text-xs font-bold uppercase tracking-wider text-neutral-200 truncate">
                {sidebarTab === "files" && "Workspace Files"}
                {sidebarTab === "tasks" && "Task DAG Runs"}
                {sidebarTab === "artifacts" && "Artifacts Vault"}
                {sidebarTab === "academic" && "Canvas Academic Hub"}
                {sidebarTab === "zones" && "Smart Home Zones"}
                {sidebarTab === "mcps" && "MCP Registry"}
              </span>
            </div>

            <div className="flex items-center gap-1.5">
              <button
                onClick={handleRefresh}
                className={`p-1.5 rounded hover:bg-jarvis-card text-neutral-400 hover:text-neutral-200 transition-colors ${
                  isRefreshing ? "animate-spin text-jarvis-cyan" : ""
                }`}
                title="Refresh Workspace Data"
              >
                <RotateCw className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {/* Quick Search Filter */}
          <div className="p-2 border-b border-jarvis-border/40 bg-jarvis-canvas/40">
            <div className="relative flex items-center">
              <Search className="w-3.5 h-3.5 text-neutral-500 absolute left-2.5 pointer-events-none" />
              <input
                type="text"
                value={sidebarSearch}
                onChange={(e) => setSidebarSearch(e.target.value)}
                placeholder="Filter items..."
                className="w-full bg-jarvis-card border border-jarvis-border/60 rounded-md pl-8 pr-7 py-1 text-xs font-mono text-neutral-200 placeholder-neutral-500 focus:outline-none focus:border-jarvis-cyan/60 transition-colors"
              />
              {sidebarSearch && (
                <button
                  onClick={() => setSidebarSearch("")}
                  className="absolute right-2 text-neutral-500 hover:text-neutral-300"
                >
                  <X className="w-3 h-3" />
                </button>
              )}
            </div>
          </div>

          {/* Tab Views */}
          <div className="flex-1 overflow-y-auto p-2 space-y-1 font-mono text-xs select-none">
            {/* 1. Files Explorer View */}
            {sidebarTab === "files" && (
              <div>
                {workspaceTree?.children ? (
                  workspaceTree.children.map((child) => renderTreeNode(child, 0))
                ) : (
                  <div className="p-4 text-center text-neutral-500 text-xs">
                    Scanning workspace files...
                  </div>
                )}
              </div>
            )}

            {/* 2. Task DAG History View */}
            {sidebarTab === "tasks" && (
              <div className="space-y-2">
                {filteredTasks.length === 0 ? (
                  <div className="p-4 text-center text-neutral-500 text-xs">
                    No task runs match your query.
                  </div>
                ) : (
                  filteredTasks.map((t) => {
                    const isSelected = currentDag?.dag_id === t.id;
                    return (
                      <div
                        key={t.id}
                        onClick={() => selectDagFromHistory(t.id)}
                        className={`p-2.5 rounded-lg border cursor-pointer transition-all ${
                          isSelected
                            ? "bg-jarvis-cyan/15 border-jarvis-cyan/60 shadow-[0_0_12px_rgba(56,189,248,0.2)]"
                            : "bg-jarvis-card hover:bg-jarvis-surface border-jarvis-border/60"
                        }`}
                      >
                        <div className="flex items-center justify-between mb-1.5">
                          <span
                            className={`text-[9px] font-mono px-1.5 py-0.5 rounded font-bold ${
                              t.status === "COMPLETED"
                                ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                                : t.status === "PAUSED_AT_GATE"
                                ? "bg-amber-500/15 text-amber-400 border border-amber-500/30"
                                : "bg-jarvis-cyan/15 text-jarvis-cyan border border-jarvis-cyan/30"
                            }`}
                          >
                            {t.status}
                          </span>
                          <span className="text-[10px] text-neutral-500">
                            {t.node_count} nodes • {t.execution_time_ms.toFixed(0)}ms
                          </span>
                        </div>
                        <p className="text-xs text-neutral-200 line-clamp-2 leading-relaxed">
                          {t.prompt}
                        </p>
                        <div className="mt-2 flex items-center justify-between text-[10px] text-neutral-500">
                          <span>{t.id}</span>
                          <span className="text-jarvis-cyan hover:underline">Inspect DAG →</span>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            )}

            {/* 3. Artifacts Vault View */}
            {sidebarTab === "artifacts" && (
              <div className="space-y-2">
                {filteredArtifacts.map((art) => (
                  <div
                    key={art.id}
                    onClick={() => art.exists && openFilePreview(art.path)}
                    className="p-2.5 rounded-lg bg-jarvis-card hover:bg-jarvis-surface border border-jarvis-border/60 cursor-pointer transition-colors group"
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-neutral-800 text-neutral-300 border border-neutral-700 font-semibold">
                        {art.category}
                      </span>
                      <span className="text-[10px] font-mono text-neutral-400">
                        {art.size_formatted}
                      </span>
                    </div>
                    <h4 className="text-xs font-bold text-neutral-100 group-hover:text-jarvis-cyan transition-colors truncate">
                      {art.title}
                    </h4>
                    <p className="text-[11px] text-neutral-400 mt-1 line-clamp-2 leading-snug">
                      {art.description}
                    </p>
                    <div className="mt-2 flex items-center justify-between text-[10px] text-neutral-500">
                      <span className="truncate max-w-[180px]">{art.path}</span>
                      <span className="text-jarvis-cyan flex items-center gap-1">
                        <Eye className="w-3 h-3" /> View
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* 4. Canvas Academic Hub View */}
            {sidebarTab === "academic" && (
              <div className="space-y-3">
                {academicCourses.map((course) => (
                  <div key={course.id} className="p-3 rounded-lg bg-jarvis-card border border-jarvis-border/60 space-y-2">
                    <div className="flex items-center justify-between border-b border-jarvis-border/40 pb-2">
                      <div>
                        <div className="flex items-center gap-1.5">
                          <GraduationCap className="w-3.5 h-3.5 text-jarvis-cyan" />
                          <h4 className="font-bold text-xs text-neutral-100">{course.code}</h4>
                        </div>
                        <p className="text-[10px] text-neutral-400 truncate max-w-[200px]">{course.title}</p>
                      </div>
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-neutral-800 text-neutral-400 border border-neutral-700">
                        {course.term}
                      </span>
                    </div>

                    <div className="space-y-2 pt-1">
                      {course.assignments.map((assign: any) => (
                        <div key={assign.id} className="p-2 rounded bg-jarvis-surface/60 border border-jarvis-border/40 text-xs">
                          <div className="flex items-center justify-between mb-1">
                            <span className="font-medium text-neutral-200 line-clamp-1">{assign.title}</span>
                          </div>
                          <div className="flex items-center justify-between text-[10px] text-neutral-400">
                            <span>Due: {assign.due}</span>
                            <span className="text-emerald-400 font-semibold">{assign.rubric_points} pts</span>
                          </div>
                          <div className="mt-2 flex items-center gap-1.5">
                            {assign.artifact_path && (
                              <button
                                onClick={() => openFilePreview(assign.artifact_path)}
                                className="flex-1 py-1 rounded bg-jarvis-panel hover:bg-jarvis-border text-neutral-200 border border-jarvis-border text-[10px] flex items-center justify-center gap-1 transition-colors"
                              >
                                <Eye className="w-3 h-3 text-jarvis-cyan" />
                                <span>Report</span>
                              </button>
                            )}
                            <button
                              onClick={() => sendCommand(`Synthesize ${course.code} ${assign.title} using Academic Split-Brain pipeline`)}
                              className="flex-1 py-1 rounded bg-jarvis-cyan/15 hover:bg-jarvis-cyan/25 text-jarvis-cyan border border-jarvis-cyan/30 text-[10px] flex items-center justify-center gap-1 transition-colors"
                            >
                              <Sparkles className="w-3 h-3" />
                              <span>Synthesize</span>
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* 5. Smart Home & Ecosystem Zones View */}
            {sidebarTab === "zones" && (
              <div className="space-y-3">
                {smartHomeZones.map((zone) => (
                  <div key={zone.id} className="p-3 rounded-lg bg-jarvis-card border border-jarvis-border/60 space-y-2">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        {zone.icon === "Laptop" && <Laptop className="w-3.5 h-3.5 text-jarvis-cyan" />}
                        {zone.icon === "Film" && <Film className="w-3.5 h-3.5 text-jarvis-gold" />}
                        {zone.icon === "Moon" && <Moon className="w-3.5 h-3.5 text-amber-400" />}
                        <h4 className="font-bold text-xs text-neutral-100">{zone.name}</h4>
                      </div>
                      <span className="text-[10px] text-jarvis-cyan font-mono">{zone.active_scene}</span>
                    </div>

                    <div className="space-y-1.5 pt-1">
                      {zone.devices.map((dev: any) => (
                        <div key={dev.entity_id} className="flex items-center justify-between p-1.5 rounded bg-jarvis-surface/60 border border-jarvis-border/40 text-[11px]">
                          <span className="text-neutral-300 truncate max-w-[160px]">{dev.name}</span>
                          {dev.type === "LIGHT" ? (
                            <button
                              onClick={() => updateLighting({ is_on: !lighting.is_on })}
                              className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold transition-colors ${
                                lighting.is_on
                                  ? "bg-jarvis-cyan/20 text-jarvis-cyan border border-jarvis-cyan/40"
                                  : "bg-neutral-800 text-neutral-500 border border-neutral-700"
                              }`}
                            >
                              {lighting.is_on ? "ON" : "OFF"}
                            </button>
                          ) : (
                            <span className="text-[10px] text-emerald-400">{dev.value || "ACTIVE"}</span>
                          )}
                        </div>
                      ))}
                    </div>

                    {/* Scene Quick Macro Trigger */}
                    <div className="pt-1">
                      {zone.id === "zone-desk" && (
                        <button
                          onClick={() => triggerProtocol("PROTOCOL_02_DEEP_SPRINT")}
                          className="w-full py-1 rounded bg-jarvis-cyan/10 hover:bg-jarvis-cyan/20 text-jarvis-cyan border border-jarvis-cyan/30 text-[10px] flex items-center justify-center gap-1 transition-colors"
                        >
                          <Flame className="w-3 h-3" /> Trigger Deep Sprint (5000K)
                        </button>
                      )}
                      {zone.id === "zone-cinema" && (
                        <button
                          onClick={() => updateLighting({ kelvin: 6500, brightness_pct: 10 })}
                          className="w-full py-1 rounded bg-jarvis-gold/10 hover:bg-jarvis-gold/20 text-jarvis-gold border border-jarvis-gold/30 text-[10px] flex items-center justify-center gap-1 transition-colors"
                        >
                          <Sun className="w-3 h-3" /> Apply Reference 6500K
                        </button>
                      )}
                      {zone.id === "zone-bedroom" && (
                        <button
                          onClick={() => updateLighting({ kelvin: 2200, brightness_pct: 15 })}
                          className="w-full py-1 rounded bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 border border-amber-500/30 text-[10px] flex items-center justify-center gap-1 transition-colors"
                        >
                          <Moon className="w-3 h-3" /> Night Sleep Protocol
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* 6. MCP Bridge Registry View */}
            {sidebarTab === "mcps" && (
              <div className="space-y-2">
                {mcpServers.map((server) => (
                  <div key={server.name} className="p-2.5 rounded-lg bg-jarvis-card border border-jarvis-border/60">
                    <div className="flex items-center justify-between mb-1">
                      <div className="flex items-center gap-1.5">
                        <span className="w-2 h-2 rounded-full bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,0.8)]" />
                        <span className="font-bold text-xs text-neutral-100">{server.name}</span>
                      </div>
                      <span className="text-[10px] font-mono text-neutral-400">{server.latency_ms}ms</span>
                    </div>
                    <div className="text-[10px] text-neutral-400 flex items-center justify-between mt-1">
                      <span>{server.tool_count || (server.tools ? server.tools.length : 0)} registered tools</span>
                      <span className="text-jarvis-cyan font-mono text-[9px] uppercase">READY</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </aside>
  );
}
