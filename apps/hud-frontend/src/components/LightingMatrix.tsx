"use client";

import React, { useState } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import { Lightbulb, Sun, Thermometer, Palette, Power, Sparkles } from "lucide-react";

export function LightingMatrix() {
  const { lighting, updateLighting } = useJarvisHudStore();
  const [customHex, setCustomHex] = useState(lighting.rgb_hex || "#38bdf8");

  const handleToggle = () => {
    updateLighting({ is_on: !lighting.is_on });
  };

  const handleBrightnessChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    updateLighting({ brightness_pct: parseInt(e.target.value, 10) });
  };

  const handleKelvinChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    updateLighting({ kelvin: parseInt(e.target.value, 10) });
  };

  const handleHexChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setCustomHex(e.target.value);
    updateLighting({ rgb_hex: e.target.value });
  };

  const setScene = (brightness: number, kelvin: number, hex: string) => {
    setCustomHex(hex);
    updateLighting({
      is_on: true,
      brightness_pct: brightness,
      kelvin: kelvin,
      rgb_hex: hex,
    });
  };

  return (
    <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
      <div className="flex items-center justify-between pb-3 border-b border-jarvis-border/40 mb-3">
        <div className="flex items-center gap-2">
          <Lightbulb className="w-4 h-4 text-jarvis-gold" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            Smart Home Lighting Studio
          </span>
        </div>
        <button
          onClick={handleToggle}
          className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-mono border transition-colors ${
            lighting.is_on
              ? "bg-jarvis-cyan/20 text-jarvis-cyan border-jarvis-cyan/40"
              : "bg-jarvis-card text-neutral-500 border-jarvis-border"
          }`}
        >
          <Power className="w-3 h-3" />
          <span>{lighting.is_on ? "POWER: ON" : "POWER: OFF"}</span>
        </button>
      </div>

      <div className="space-y-4">
        {/* Brightness Slider */}
        <div className="space-y-1.5">
          <div className="flex justify-between text-xs font-mono text-neutral-300">
            <span className="flex items-center gap-1.5 text-neutral-400">
              <Sun className="w-3.5 h-3.5 text-jarvis-cyan" /> Brightness
            </span>
            <span className="text-jarvis-cyan font-semibold">{lighting.brightness_pct}%</span>
          </div>
          <input
            type="range"
            min="1"
            max="100"
            value={lighting.brightness_pct}
            onChange={handleBrightnessChange}
            className="w-full accent-jarvis-cyan bg-jarvis-card h-1.5 rounded-lg appearance-none cursor-pointer"
          />
        </div>

        {/* Kelvin Color Temp Slider with visible warm-to-cool visual track */}
        <div className="space-y-1.5">
          <div className="flex justify-between text-xs font-mono text-neutral-300">
            <span className="flex items-center gap-1.5 text-neutral-400">
              <Thermometer className="w-3.5 h-3.5 text-amber-400" /> Color Temp (Kelvin)
            </span>
            <span className="text-amber-300 font-semibold">{lighting.kelvin}K</span>
          </div>
          <input
            type="range"
            min="2000"
            max="6500"
            step="100"
            value={lighting.kelvin}
            onChange={handleKelvinChange}
            className="w-full accent-amber-400 bg-gradient-to-r from-amber-600 via-amber-200 to-sky-300 h-1.5 rounded-lg appearance-none cursor-pointer"
          />
        </div>

        {/* Custom Hex Color Picker */}
        <div className="flex items-center justify-between p-2 rounded bg-jarvis-card/80 border border-jarvis-border text-xs font-mono">
          <span className="flex items-center gap-1.5 text-neutral-400">
            <Palette className="w-3.5 h-3.5" style={{ color: customHex }} /> RGB Accent Hex
          </span>
          <div className="flex items-center gap-2">
            <input
              type="color"
              value={customHex}
              onChange={handleHexChange}
              className="w-6 h-6 rounded border border-jarvis-border bg-transparent cursor-pointer"
            />
            <span className="text-neutral-200 uppercase font-semibold">{customHex}</span>
          </div>
        </div>

        {/* Scene Presets */}
        <div className="grid grid-cols-3 gap-2 pt-1">
          <button
            onClick={() => setScene(85, 5000, "#38bdf8")}
            className="p-2 rounded-lg bg-jarvis-card hover:bg-jarvis-surface border border-jarvis-border text-left transition-colors"
          >
            <div className="text-[11px] font-mono font-semibold text-jarvis-cyan">Deep Code</div>
            <div className="text-[9px] font-mono text-neutral-400">5000K · 85%</div>
          </button>

          <button
            onClick={() => setScene(10, 6500, "#60a5fa")}
            className="p-2 rounded-lg bg-jarvis-card hover:bg-jarvis-surface border border-jarvis-border text-left transition-colors"
          >
            <div className="text-[11px] font-mono font-semibold text-blue-300">Cinema Bias</div>
            <div className="text-[9px] font-mono text-neutral-400">6500K · 10%</div>
          </button>

          <button
            onClick={() => setScene(15, 2200, "#fbbf24")}
            className="p-2 rounded-lg bg-jarvis-card hover:bg-jarvis-surface border border-jarvis-border text-left transition-colors"
          >
            <div className="text-[11px] font-mono font-semibold text-amber-400">Night Sleep</div>
            <div className="text-[9px] font-mono text-neutral-400">2200K · 15%</div>
          </button>
        </div>
      </div>
    </div>
  );
}
