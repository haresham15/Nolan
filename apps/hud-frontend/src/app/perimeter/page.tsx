"use client";

import React, { useEffect } from "react";

export default function PerimeterOverlayPage() {
  useEffect(() => {
    document.documentElement.style.background = "transparent";
    document.body.style.background = "transparent";
  }, []);

  return (
    <div
      data-nolan-transparent-window="true"
      aria-hidden="true"
      className="fixed inset-0 w-screen h-screen bg-transparent pointer-events-none select-none border-[3px] border-[#FF4D1C] shadow-[inset_0_0_24px_rgba(255,77,28,0.28)]"
    >
      <div className="absolute top-0 right-0 pointer-events-none px-2.5 py-1 bg-[#06080C]/85 border-b border-l border-[#FF4D1C]/70 rounded-bl text-[10px] font-mono uppercase tracking-[0.18em] text-[#FF4D1C]">
        OS CONTROL ACTIVE • F12 ABORT
      </div>
    </div>
  );
}
