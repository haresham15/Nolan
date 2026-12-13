"use client";

import React, { useEffect } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import { TopBar } from "@/components/shell/TopBar";
import { NavigationRail } from "@/components/shell/NavigationRail";
import { RightInspector } from "@/components/shell/RightInspector";
import { ContextualVoiceDock } from "@/components/shell/ContextualVoiceDock";
import { ApprovalModal } from "@/components/shell/ApprovalModal";
import { SpotlightCommandBar } from "@/components/SpotlightCommandBar";
import { FilePreviewModal } from "@/components/FilePreviewModal";

// Redesigned Route Views
import { OverviewView } from "@/components/views/OverviewView";
import { OrbView } from "@/components/views/OrbView";
import { CommandView } from "@/components/views/CommandView";
import { AutonomyView } from "@/components/views/AutonomyView";
import { RunsView } from "@/components/views/RunsView";
import { ProjectsView } from "@/components/views/ProjectsView";
import { StudyView } from "@/components/views/StudyView";
import { EnvironmentView } from "@/components/views/EnvironmentView";
import { AgentsView } from "@/components/views/AgentsView";
import { MemoryView } from "@/components/views/MemoryView";
import { IntegrationsView } from "@/components/views/IntegrationsView";
import { SettingsView } from "@/components/views/SettingsView";

export default function JarvisHudDashboard() {
  const activeRoute = useJarvisHudStore((s) => s.activeRoute);

  useEffect(() => {
    useJarvisHudStore.getState().initWebSocket();
    useJarvisHudStore.getState().loadInitialData();

    // Zero-flash atomic handoff: notify Tauri desktop shell that frontend is hydrated and painted
    if (typeof window !== "undefined" && (window as any).__TAURI__?.core) {
      setTimeout(() => {
        (window as any).__TAURI__.core.invoke("close_splash");
      }, 80);
    }
  }, []);

  const renderActiveRoute = () => {
    switch (activeRoute) {
      case "overview":
        return <OverviewView />;
      case "orb":
        return <OrbView />;
      case "command":
        return <CommandView />;
      case "autonomy":
        return <AutonomyView />;
      case "runs":
        return <RunsView />;
      case "projects":
        return <ProjectsView />;
      case "study":
        return <StudyView />;
      case "environment":
        return <EnvironmentView />;
      case "agents":
        return <AgentsView />;
      case "memory":
        return <MemoryView />;
      case "integrations":
        return <IntegrationsView />;
      case "settings":
        return <SettingsView />;
      default:
        return <OverviewView />;
    }
  };

  return (
    <div className="h-screen w-screen flex flex-col bg-jarvis-canvas text-neutral-100 overflow-hidden font-sans">
      {/* 1. Global 60px Top Bar */}
      <TopBar />

      {/* 2. Middle Body: Sidebar + Active Route Content + Optional Inspector */}
      <div className="flex-1 flex overflow-hidden min-h-0">
        {/* Labeled Collapsible Sidebar (220px expanded / 64px collapsed) */}
        <NavigationRail />

        {/* Dynamic Route Content Canvas with 20-28px gutters */}
        <main className="flex-1 overflow-y-auto px-6 py-5 min-w-0">
          {renderActiveRoute()}
        </main>

        {/* Resizable / Toggleable Right Inspector Panel (320-360px) */}
        <RightInspector />
      </div>

      {/* 3. Non-Occluding Contextual Voice Dock (Fixed Bottom-Right) */}
      <ContextualVoiceDock />

      {/* 4. Overlays & Dialogs */}
      <SpotlightCommandBar />
      <FilePreviewModal />
      <ApprovalModal />
    </div>
  );
}
