"use client";

import React from "react";
import { useNolanHudStore } from "@/store/hudStore";
import { ProjectsView } from "@/components/views/ProjectsView";
import { StudyView } from "@/components/views/StudyView";

/**
 * Placeholder shell for Work workspace (replaced in Task 3).
 */
export function WorkWorkspace() {
  const subTab = useNolanHudStore((s) => s.workspaceSubTabs.work);

  switch (subTab) {
    case "study":
      return <StudyView />;
    case "repos":
    case "diff":
    default:
      return <ProjectsView />;
  }
}
