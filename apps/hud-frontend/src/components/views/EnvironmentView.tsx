"use client";

import React, { useState } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import {
  Home,
  Sun,
  Moon,
  Flame,
  Volume2,
  Tv,
  Laptop,
  Film,
  Sliders,
  Power,
  Music,
  CheckCircle2,
} from "lucide-react";

export function EnvironmentView() {
  const { lighting, updateLighting, triggerProtocol, smartHomeZones } = useJarvisHudStore();
  const [activeZoneId, setActiveZoneId] = useState("zone-desk");
  const [volume, setVolume] = useState(65);

  const handleBrightnessChange = (val: number) => {
    updateLighting({ brightness_pct: val });
  };

  const handleKelvinChange = (val: number) => {
    updateLighting({ kelvin: val });
  };

  const handleToggle = () => {
    updateLighting({ is_on: !lighting.is_on });
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12 font-sans select-none">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-jarvis-border/70">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-xs font-mono text-jarvis-cyan px-2 py-0.5 rounded bg-jarvis-cyan/10 border border-jarvis-cyan/30 font-semibold">
              Home Assistant & LAN Matter Hub
            </span>
            <span className="text-xs font-mono text-neutral-400">Philips Hue Bridge • Online</span>
          </div>
          <h2 className="text-xl font-bold text-neutral-100 tracking-tight">
            Environment & Smart Home Command
          </h2>
          <p className="text-sm text-neutral-400 mt-0.5">
            Continuous lighting states, Kelvin color temperature calibration, and physical IoT macros
          </p>
        </div>

        {/* Master Power Toggle */}
        <button
          onClick={handleToggle}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-mono font-bold transition-all shadow-sm ${
            lighting.is_on
              ? "bg-jarvis-cyan text-neutral-950 hover:bg-jarvis-cyan/90 shadow-[0_0_12px_rgba(56,189,248,0.3)]"
              : "bg-jarvis-panel text-neutral-400 hover:text-neutral-200 border border-jarvis-border"
          }`}
        >
          <Power className="w-4 h-4" />
          <span>{lighting.is_on ? "Lighting ON" : "Lighting OFF"}</span>
        </button>
      </div>

      {/* Verified Context Scene Macros */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Deep Code / Sprint */}
        <div className="p-5 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Flame className="w-5 h-5 text-jarvis-cyan" />
              <h3 className="font-sans font-bold text-sm text-neutral-100">Deep Sprint</h3>
            </div>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-jarvis-surface text-neutral-300 border border-jarvis-border">
              5000K • 80%
            </span>
          </div>
          <p className="text-xs text-neutral-400 leading-relaxed font-sans">
            Sets workstation lightbar to neutral daylight, triggers Windows/iOS Do Not Disturb, and tiles IDE 65/35.
          </p>
          <button
            onClick={() => triggerProtocol("PROTOCOL_02_DEEP_SPRINT")}
            className="w-full py-2 rounded-lg bg-jarvis-surface hover:bg-jarvis-card text-jarvis-cyan border border-jarvis-border font-sans font-semibold text-xs transition-colors"
          >
            Activate Deep Sprint
          </button>
        </div>

        {/* Cinema / Color Grading */}
        <div className="p-5 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sun className="w-5 h-5 text-jarvis-gold" />
              <h3 className="font-sans font-bold text-sm text-neutral-100">Cinema 6500K</h3>
            </div>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-jarvis-surface text-neutral-300 border border-jarvis-border">
              6500K • 10%
            </span>
          </div>
          <p className="text-xs text-neutral-400 leading-relaxed font-sans">
            Dims room lights to bias-lighting 6500K reference standard for DaVinci Resolve color grading.
          </p>
          <button
            onClick={() => updateLighting({ kelvin: 6500, brightness_pct: 10 })}
            className="w-full py-2 rounded-lg bg-jarvis-surface hover:bg-jarvis-card text-jarvis-gold border border-jarvis-border font-sans font-semibold text-xs transition-colors"
          >
            Activate Cinema Bias
          </button>
        </div>

        {/* Night Protocol */}
        <div className="p-5 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Moon className="w-5 h-5 text-amber-400" />
              <h3 className="font-sans font-bold text-sm text-neutral-100">Night Sleep Protocol</h3>
            </div>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-jarvis-surface text-neutral-300 border border-jarvis-border">
              2200K • 15%
            </span>
          </div>
          <p className="text-xs text-neutral-400 leading-relaxed font-sans">
            Transitions ambient lighting to warm amber, audits tomorrow&apos;s morning schedule, and confirms iPhone alarm.
          </p>
          <button
            onClick={() => updateLighting({ kelvin: 2200, brightness_pct: 15 })}
            className="w-full py-2 rounded-lg bg-jarvis-surface hover:bg-jarvis-card text-amber-400 border border-jarvis-border font-sans font-semibold text-xs transition-colors"
          >
            Activate Sleep Protocol
          </button>
        </div>
      </section>

      {/* Continuous Sliders & Active Fixture Controls */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Continuous Lighting Calibration */}
        <div className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-5">
          <div className="flex items-center justify-between border-b border-jarvis-border/60 pb-3">
            <div>
              <h3 className="font-sans font-bold text-sm text-neutral-100">
                Desk Arc Lightbar Calibration
              </h3>
              <p className="text-xs text-neutral-400 mt-0.5">Entity: light.desk_lightbar (LAN Local)</p>
            </div>
            <div
              className="w-6 h-6 rounded-full border border-neutral-600 shadow-md"
              style={{ backgroundColor: lighting.rgb_hex }}
            />
          </div>

          {/* Brightness Slider */}
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs font-mono">
              <span className="text-neutral-300">Brightness</span>
              <span className="text-jarvis-cyan font-bold">{lighting.brightness_pct}%</span>
            </div>
            <input
              type="range"
              min={0}
              max={100}
              value={lighting.brightness_pct}
              onChange={(e) => handleBrightnessChange(Number(e.target.value))}
              className="w-full accent-jarvis-cyan cursor-pointer h-2 bg-jarvis-surface rounded-lg appearance-none"
            />
          </div>

          {/* Kelvin Slider */}
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs font-mono">
              <span className="text-neutral-300">Color Temperature</span>
              <span className="text-amber-400 font-bold">{lighting.kelvin}K</span>
            </div>
            <input
              type="range"
              min={2200}
              max={6500}
              step={100}
              value={lighting.kelvin}
              onChange={(e) => handleKelvinChange(Number(e.target.value))}
              className="w-full accent-amber-400 cursor-pointer h-2 bg-jarvis-surface rounded-lg appearance-none"
            />
            <div className="flex items-center justify-between text-[10px] font-mono text-neutral-500">
              <span>Warm Amber (2200K)</span>
              <span>Neutral (5000K)</span>
              <span>Cool Bias (6500K)</span>
            </div>
          </div>
        </div>

        {/* Right: Audio Output & Media Queue */}
        <div className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-5">
          <div className="flex items-center justify-between border-b border-jarvis-border/60 pb-3">
            <div>
              <h3 className="font-sans font-bold text-sm text-neutral-100">
                Desktop Audio & Output Routing
              </h3>
              <p className="text-xs text-neutral-400 mt-0.5">WASAPI Loopback • Studio Monitors</p>
            </div>
            <Volume2 className="w-4 h-4 text-jarvis-cyan" />
          </div>

          <div className="p-4 rounded-xl bg-jarvis-surface border border-jarvis-border/60 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-lg bg-jarvis-card flex items-center justify-center">
                <Music className="w-5 h-5 text-jarvis-cyan" />
              </div>
              <div>
                <span className="text-xs font-bold text-neutral-100">Max Richter — On The Nature of Daylight</span>
                <p className="text-[11px] font-mono text-neutral-400">FLAC 24-bit / 96kHz • Desktop Audio</p>
              </div>
            </div>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 font-semibold">
              Playing
            </span>
          </div>

          {/* Volume Slider */}
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs font-mono">
              <span className="text-neutral-300">Master Output Volume</span>
              <span className="text-neutral-200 font-bold">{volume}%</span>
            </div>
            <input
              type="range"
              min={0}
              max={100}
              value={volume}
              onChange={(e) => setVolume(Number(e.target.value))}
              className="w-full accent-jarvis-cyan cursor-pointer h-2 bg-jarvis-surface rounded-lg appearance-none"
            />
          </div>
        </div>
      </section>
    </div>
  );
}
