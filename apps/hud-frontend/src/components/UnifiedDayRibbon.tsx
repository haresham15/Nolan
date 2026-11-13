"use client";

import React from "react";
import { Calendar, Clock, CheckSquare, AlertCircle } from "lucide-react";

export function UnifiedDayRibbon() {
  const events = [
    { time: "10:20 AM", title: "CSE 3461 Computer Networks", tag: "Class", room: "Dreese 113", type: "academic" },
    { time: "01:30 PM", title: "Syntinuum Podcast Pre-Production", tag: "Deep Work", room: "Studio Desk", type: "focus" },
    { time: "04:00 PM", title: "Multi-Agent System Architecture Sync", tag: "Meeting", room: "Discord / Meet", type: "work" },
    { time: "11:59 PM", title: "Russian Cinema Essay Submission", tag: "Canvas LMS", room: "Online Portal", type: "deadline" },
  ];

  return (
    <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
      <div className="flex items-center justify-between pb-3 border-b border-jarvis-border/40 mb-3">
        <div className="flex items-center gap-2">
          <Calendar className="w-4 h-4 text-jarvis-cyan" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            Unified Day Ribbon (Calendar · Tempo · Canvas)
          </span>
        </div>
        <span className="text-[10px] font-mono text-neutral-400">
          Sync: 12s ago
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        {events.map((ev, i) => (
          <div
            key={i}
            className="p-2.5 rounded-lg bg-jarvis-card/80 border border-jarvis-border/60 hover:border-jarvis-cyan/40 transition-colors"
          >
            <div className="flex items-center justify-between text-[10px] font-mono mb-1">
              <span className="text-jarvis-cyan font-semibold flex items-center gap-1">
                <Clock className="w-3 h-3" /> {ev.time}
              </span>
              <span
                className={`px-1.5 py-0.2 rounded ${
                  ev.type === "deadline"
                    ? "bg-amber-500/10 text-amber-300 border border-amber-500/20"
                    : "bg-jarvis-surface text-neutral-400"
                }`}
              >
                {ev.tag}
              </span>
            </div>
            <div className="text-xs font-medium text-neutral-200 line-clamp-1">{ev.title}</div>
            <div className="text-[10px] font-mono text-neutral-500 mt-1">{ev.room}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
