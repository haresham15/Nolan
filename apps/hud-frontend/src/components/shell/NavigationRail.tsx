"use client";

import React, { useEffect } from "react";
import { useJarvisHudStore, ActiveRoute } from "@/store/hudStore";
import { motion } from "framer-motion";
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
  Sparkles,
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
  const activeNeonWorkers = useJarvisHudStore((s) => s.neonWorkers.filter((w) => w.status !== "COMPLETED" && w.status !== "FAILED").length);
  const orbMood = useJarvisHudStore((s) => s.orbMood);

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
    badgeVariant?: "default" | "active" | "warn" | "pulse";
  }[] = [
    { id: "overview", label: "Overview", icon: Compass },
    {
      id: "orb",
      label: "Orb",
      icon: Sparkles,
      badge: orbMood === "APPROVAL_REQUIRED" ? "Gate" : undefined,
      badgeVariant: "warn",
    },
    {
      id: "command",
      label: "Command",
      icon: Terminal,
      badge: commandState !== "idle" && commandState !== "completed" ? "Live" : undefined,
      badgeVariant: "active",
    },
    {
      id: "autonomy",
      label: "Autonomy",
      icon: Radio,
      badge: pendingGatesLength > 0 ? `${pendingGatesLength}` : undefined,
      badgeVariant: "warn",
    },
    { id: "runs", label: "Runs", icon: History },
    { id: "projects", label: "Projects", icon: FolderGit2 },
    { id: "study", label: "Study", icon: GraduationCap },
    { id: "environment", label: "Environment", icon: Home },
  ];

  const systemNavItems: {
    id: ActiveRoute;
    label: string;
    icon: React.ElementType;
    badge?: string | number;
    badgeVariant?: "default" | "active" | "warn";
  }[] = [
    { id: "agents", label: "Agents", icon: Cpu },
    { id: "memory", label: "Memory", icon: Brain },
    { id: "integrations", label: "Integrations", icon: Network },
    {
      id: "settings",
      label: "Settings",
      icon: Shield,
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
      badgeVariant?: "default" | "active" | "warn" | "pulse";
    };
  }) => {
    const Icon = item.icon;
    const isActive = activeRoute === item.id;

    return (
      <button
        onClick={() => setActiveRoute(item.id)}
        className={`w-full flex items-center gap-3 px-3 py-2 rounded-md text-xs font-sans font-medium transition-colors group relative cursor-pointer ${
          isActive
            ? "text-white bg-white/[0.08]"
            : "text-neutral-400 hover:text-neutral-200 hover:bg-white/[0.04]"
        } ${!sidebarOpen ? "justify-center px-2" : ""}`}
        title={item.label}
      >
        {isActive && (
          <div className="absolute left-0 top-1 bottom-1 w-0.5 rounded-full bg-[#00E5FF]" />
        )}

        <Icon
          className={`w-4 h-4 shrink-0 transition-colors ${
            isActive ? "text-[#00E5FF]" : "text-neutral-400 group-hover:text-neutral-200"
          }`}
        />

        {sidebarOpen && (
          <span className="truncate text-left flex-1 font-sans">
            {item.label}
          </span>
        )}

        {sidebarOpen && item.badge !== undefined && (
          <span
            className={`px-1.5 py-0.2 rounded text-[10px] font-mono font-semibold ${
              item.badgeVariant === "warn"
                ? "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                : item.badgeVariant === "active"
                ? "bg-[#00E5FF]/20 text-[#00E5FF] border border-[#00E5FF]/40"
                : "bg-white/10 text-neutral-300"
            }`}
          >
            {item.badge}
          </span>
        )}

        {!sidebarOpen && item.badge !== undefined && (
          <span
            className={`absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full ${
              item.badgeVariant === "warn"
                ? "bg-amber-400"
                : "bg-[#00E5FF]"
            }`}
          />
        )}
      </button>
    );
  };

  return (
    <aside
      className={`h-full bg-[#0A0D14] border-r border-white/10 flex flex-col justify-between transition-all duration-200 select-none shrink-0 z-20 ${
        sidebarOpen ? "w-56 p-3" : "w-14 p-2"
      }`}
    >
      {/* Top Navigation Sections */}
      <div className="space-y-5">
        {/* Main Section */}
        <div>
          {sidebarOpen && (
            <div className="px-3 pb-2 text-[10px] font-mono uppercase tracking-wider text-neutral-500 font-semibold">
              Workspace
            </div>
          )}
          <nav className="space-y-0.5">
            {mainNavItems.map((item) => (
              <NavButton key={item.id} item={item} />
            ))}
          </nav>
        </div>

        {/* System Section */}
        <div>
          {sidebarOpen && (
            <div className="px-3 pb-2 text-[10px] font-mono uppercase tracking-wider text-neutral-500 font-semibold">
              System
            </div>
          )}
          <nav className="space-y-0.5">
            {systemNavItems.map((item) => (
              <NavButton key={item.id} item={item} />
            ))}
          </nav>
        </div>
      </div>

      {/* Dedicated Bottom Rail Footer */}
      <div className="pt-3 border-t border-white/10 space-y-2 pb-1">
        {/* Pending Approval Warning Alert */}
        {pendingGatesLength > 0 && sidebarOpen && (
          <div className="p-2.5 rounded bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 text-amber-400 animate-pulse" />
            <div className="min-w-0">
              <span className="font-sans font-medium text-xs block text-amber-300">
                {pendingGatesLength} Gate Pending
              </span>
            </div>
          </div>
        )}

        {/* Sidebar Collapse Toggle Button */}
        <button
          onClick={toggleSidebar}
          className={`w-full flex items-center gap-2 px-2.5 py-1.5 rounded text-xs font-sans text-neutral-400 hover:text-neutral-200 hover:bg-white/5 transition-colors cursor-pointer ${
            !sidebarOpen ? "justify-center px-1" : ""
          }`}
          title={sidebarOpen ? "Collapse sidebar (Ctrl+B)" : "Expand sidebar (Ctrl+B)"}
        >
          {sidebarOpen ? (
            <>
              <PanelLeftClose className="w-4 h-4 text-neutral-400" />
              <span>Collapse</span>
              <kbd className="ml-auto text-[10px] bg-black/50 px-1.5 py-0.5 rounded border border-white/10 text-neutral-500 font-mono">
                Ctrl+B
              </kbd>
            </>
          ) : (
            <PanelLeftOpen className="w-4 h-4 text-neutral-400" />
          )}
        </button>
      </div>
    </aside>
  );
}
