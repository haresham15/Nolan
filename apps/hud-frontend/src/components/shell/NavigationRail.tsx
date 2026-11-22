"use client";

import React, { useEffect } from "react";
import { useJarvisHudStore, ActiveRoute } from "@/store/hudStore";
import {
  Compass,
  Terminal,
  History,
  FolderGit2,
  GraduationCap,
  Home,
  Cpu,
  Brain,
  Network,
  Shield,
  PanelLeftClose,
  PanelLeftOpen,
  AlertTriangle,
  Radio,
} from "lucide-react";

export function NavigationRail() {
  const activeRoute = useJarvisHudStore((s) => s.activeRoute);
  const setActiveRoute = useJarvisHudStore((s) => s.setActiveRoute);
  const sidebarOpen = useJarvisHudStore((s) => s.sidebarOpen);
  const toggleSidebar = useJarvisHudStore((s) => s.toggleSidebar);
  const commandState = useJarvisHudStore((s) => s.commandState);
  const taskHistoryLength = useJarvisHudStore((s) => s.taskHistory.length);
  const pendingGatesLength = useJarvisHudStore((s) => s.pendingGates.length);
  const mcpServersLength = useJarvisHudStore((s) => s.mcpServers.length);
  const activeHooksCount = useJarvisHudStore((s) => s.hooks.filter((h) => h.enabled).length);
  const activeCall = useJarvisHudStore((s) => s.activeCall);

  // Keyboard shortcut Ctrl+B to toggle sidebar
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

  const mainNavItems: {
    id: ActiveRoute;
    label: string;
    icon: React.ElementType;
    badge?: string | number;
    badgeColor?: string;
  }[] = [
    { id: "overview", label: "Overview", icon: Compass },
    {
      id: "command",
      label: "Command",
      icon: Terminal,
      badge: commandState !== "idle" && commandState !== "completed" ? "Active" : undefined,
      badgeColor: "bg-jarvis-cyan text-neutral-950",
    },
    {
      id: "autonomy",
      label: "Autonomy",
      icon: Radio,
      badge: activeCall ? "LIVE CALL" : activeHooksCount > 0 ? activeHooksCount : undefined,
      badgeColor: activeCall ? "bg-emerald-400 text-neutral-950" : undefined,
    },
    {
      id: "runs",
      label: "Runs",
      icon: History,
      badge: taskHistoryLength > 0 ? taskHistoryLength : undefined,
    },
    { id: "projects", label: "Projects", icon: FolderGit2 },
    { id: "study", label: "Study", icon: GraduationCap },
    { id: "environment", label: "Environment", icon: Home },
  ];

  const systemNavItems: {
    id: ActiveRoute;
    label: string;
    icon: React.ElementType;
    badge?: string | number;
    badgeColor?: string;
  }[] = [
    { id: "agents", label: "Agents & usage", icon: Cpu },
    { id: "memory", label: "Memory", icon: Brain },
    {
      id: "integrations",
      label: "Integrations",
      icon: Network,
      badge: mcpServersLength || 11,
    },
    {
      id: "settings",
      label: "Settings & security",
      icon: Shield,
      badge: pendingGatesLength > 0 ? pendingGatesLength : undefined,
      badgeColor: "bg-amber-400 text-neutral-950",
    },
  ];

  const NavButton = ({
    item,
  }: {
    item: {
      id: ActiveRoute;
      label: string;
      icon: React.ElementType;
      badge?: string | number;
      badgeColor?: string;
    };
  }) => {
    const Icon = item.icon;
    const isActive = activeRoute === item.id;

    return (
      <button
        onClick={() => setActiveRoute(item.id)}
        className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-sans font-medium transition-all group relative ${
          isActive
            ? "bg-jarvis-panel text-neutral-100 border border-jarvis-border/80 shadow-sm"
            : "text-neutral-400 hover:text-neutral-200 hover:bg-jarvis-panel/50 border border-transparent"
        } ${!sidebarOpen ? "justify-center px-2" : ""}`}
        title={item.label}
      >
        {/* Active border accent */}
        {isActive && (
          <div className="absolute left-0 top-1.5 bottom-1.5 w-1 rounded-r bg-jarvis-cyan shadow-[0_0_8px_rgba(56,189,248,0.5)]" />
        )}

        <Icon
          className={`w-4 h-4 shrink-0 transition-colors ${
            isActive ? "text-jarvis-cyan" : "text-neutral-400 group-hover:text-neutral-200"
          }`}
        />

        {sidebarOpen && (
          <span className="truncate text-left flex-1 font-sans text-sm">
            {item.label}
          </span>
        )}

        {sidebarOpen && item.badge !== undefined && (
          <span
            className={`px-1.5 py-0.5 rounded text-[10px] font-mono font-semibold ${
              item.badgeColor || "bg-jarvis-card text-neutral-400 border border-jarvis-border/60"
            }`}
          >
            {item.badge}
          </span>
        )}

        {!sidebarOpen && item.badge !== undefined && (
          <span className="absolute top-1 right-1 w-2 h-2 rounded-full bg-jarvis-cyan" />
        )}
      </button>
    );
  };

  return (
    <aside
      className={`h-full bg-jarvis-surface border-r border-jarvis-border/80 flex flex-col justify-between transition-all duration-200 select-none shrink-0 z-20 ${
        sidebarOpen ? "w-60 p-3" : "w-16 p-2"
      }`}
    >
      {/* Top Nav Items */}
      <div className="space-y-6">
        {/* Main Section */}
        <div>
          {sidebarOpen && (
            <div className="px-3 pb-2 text-[11px] font-mono uppercase tracking-wider text-neutral-500 font-semibold">
              Main
            </div>
          )}
          <nav className="space-y-1">
            {mainNavItems.map((item) => (
              <NavButton key={item.id} item={item} />
            ))}
          </nav>
        </div>

        {/* System Section */}
        <div>
          {sidebarOpen && (
            <div className="px-3 pb-2 text-[11px] font-mono uppercase tracking-wider text-neutral-500 font-semibold">
              System
            </div>
          )}
          <nav className="space-y-1">
            {systemNavItems.map((item) => (
              <NavButton key={item.id} item={item} />
            ))}
          </nav>
        </div>
      </div>

      {/* Bottom Area: Approval Alert + Collapse Toggle */}
      <div className="pt-3 border-t border-jarvis-border/60 space-y-2">
        {/* Pending Approval Warning Capsule */}
        {pendingGatesLength > 0 && sidebarOpen && (
          <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 text-amber-400 animate-pulse" />
            <div className="min-w-0">
              <span className="font-semibold">{pendingGatesLength} action pending</span>
              <p className="text-[11px] text-amber-400/80 truncate">Requires your approval</p>
            </div>
          </div>
        )}

        {/* Sidebar Collapse Toggle */}
        <button
          onClick={toggleSidebar}
          className={`w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-mono text-neutral-400 hover:text-neutral-200 hover:bg-jarvis-panel transition-colors ${
            !sidebarOpen ? "justify-center px-1" : ""
          }`}
          title={sidebarOpen ? "Collapse sidebar (Ctrl+B)" : "Expand sidebar (Ctrl+B)"}
        >
          {sidebarOpen ? (
            <>
              <PanelLeftClose className="w-4 h-4" />
              <span>Collapse</span>
              <kbd className="ml-auto text-[10px] bg-jarvis-card px-1 py-0.2 rounded border border-jarvis-border text-neutral-500">
                Ctrl+B
              </kbd>
            </>
          ) : (
            <PanelLeftOpen className="w-4 h-4" />
          )}
        </button>
      </div>
    </aside>
  );
}
