"use client";

import React from "react";
import { useNolanHudStore } from "@/store/hudStore";
import { RunsView } from "@/components/views/RunsView";
import { AgentsView } from "@/components/views/AgentsView";
import { AutonomyView } from "@/components/views/AutonomyView";

/**
 * Placeholder shell for Fleet workspace (replaced in Task 3).
 */
export function FleetWorkspace() {
  const subTab = useNolanHudStore((s) => s.workspaceSubTabs.fleet);

  switch (subTab) {
    case "agents":
      return <AgentsView />;
    case "autonomy":
      return <AutonomyView />;
    case "a2a":
    case "runs":
    default:
      return <RunsView />;
  }
}
