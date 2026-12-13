"use client";

import React from "react";
import { useNolanHudStore } from "@/store/hudStore";
import { OrbView } from "@/components/views/OrbView";
import { CommandView } from "@/components/views/CommandView";
import { OverviewView } from "@/components/views/OverviewView";

/**
 * Placeholder shell for Mission workspace (replaced in Task 3).
 */
export function MissionWorkspace() {
  const subTab = useNolanHudStore((s) => s.workspaceSubTabs.mission);

  switch (subTab) {
    case "command":
      return <CommandView />;
    case "overview":
    case "screen":
      return <OverviewView />;
    case "orb":
    default:
      return <OrbView />;
  }
}
