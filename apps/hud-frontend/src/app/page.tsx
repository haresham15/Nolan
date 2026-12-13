"use client";

import React, { useEffect } from "react";
import { useNolanHudStore } from "@/store/hudStore";
import { TopBar } from "@/components/shell/TopBar";
import { NavigationRail } from "@/components/shell/NavigationRail";
import { ContextualActionDrawer } from "@/components/shell/ContextualActionDrawer";
import { BottomTelemetryBar } from "@/components/shell/BottomTelemetryBar";
import { ApprovalModal } from "@/components/shell/ApprovalModal";
import { NolanMiniOrb } from "@/components/NolanMiniOrb";
import { SpotlightCommandBar } from "@/components/SpotlightCommandBar";
import { FilePreviewModal } from "@/components/FilePreviewModal";
import { MissionWorkspace } from "@/components/workspaces/MissionWorkspace";
import { WorkWorkspace } from "@/components/workspaces/WorkWorkspace";
import { FleetWorkspace } from "@/components/workspaces/FleetWorkspace";
import { SystemWorkspace } from "@/components/workspaces/SystemWorkspace";

export default function NolanHudDashboard() {
  const activeWorkspace = useNolanHudStore((s) => s.activeWorkspace);
  const inspectorOpen = useNolanHudStore((s) => s.inspectorOpen);

  useEffect(() => {
    useNolanHudStore.getState().initWebSocket();
    useNolanHudStore.getState().loadInitialData();

    // Zero-flash atomic handoff: notify Tauri desktop shell that frontend is hydrated and painted
    if (typeof window !== "undefined" && (window as any).__TAURI__?.core) {
      setTimeout(() => {
        (window as any).__TAURI__.core.invoke("close_splash");
      }, 80);
    }
  }, []);

  const renderWorkspace = () => {
    switch (activeWorkspace) {
      case "work":
        return <WorkWorkspace />;
      case "fleet":
        return <FleetWorkspace />;
      case "system":
        return <SystemWorkspace />;
      case "mission":
      default:
        return <MissionWorkspace />;
    }
  };

  return (
    <div className="h-screen w-screen flex flex-col bg-jarvis-canvas text-[#F4F7FB] overflow-hidden font-sans">
      {/* 1. Global Top Bar */}
      <TopBar />

      {/* 2. Middle Body: 4-Workspace Rail + Active Workspace Canvas + Contextual Action Drawer */}
      <div className="flex-1 flex overflow-hidden min-h-0 relative">
        <NavigationRail />

        <main className="flex-1 overflow-y-auto px-6 py-5 min-w-0">
          {renderWorkspace()}
        </main>

        <ContextualActionDrawer />

        {/* Persistent Mini-Orb Anchor (shifts left of open drawer to avoid overlapping controls) */}
        <div
          className={`fixed bottom-12 z-30 transition-[right] duration-200 motion-reduce:transition-none ${
            inspectorOpen ? "right-[21rem] 2xl:right-[25rem]" : "right-4"
          }`}
        >
          <NolanMiniOrb />
        </div>
      </div>

      {/* 3. Live Voice & F12 Kill-Switch Telemetry Bar */}
      <BottomTelemetryBar />

      {/* 4. Overlays & Dialogs */}
      <SpotlightCommandBar />
      <FilePreviewModal />
      <ApprovalModal />
    </div>
  );
}
