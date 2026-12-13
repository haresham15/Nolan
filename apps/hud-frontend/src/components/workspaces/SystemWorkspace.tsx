"use client";

import React from "react";
import { useNolanHudStore } from "@/store/hudStore";
import { MemoryView } from "@/components/views/MemoryView";
import { IntegrationsView } from "@/components/views/IntegrationsView";
import { EnvironmentView } from "@/components/views/EnvironmentView";
import { SettingsView } from "@/components/views/SettingsView";

/**
 * Placeholder shell for System workspace (replaced in Task 3).
 */
export function SystemWorkspace() {
  const subTab = useNolanHudStore((s) => s.workspaceSubTabs.system);

  switch (subTab) {
    case "integrations":
      return <IntegrationsView />;
    case "environment":
      return <EnvironmentView />;
    case "settings":
      return <SettingsView />;
    case "memory":
    default:
      return <MemoryView />;
  }
}
