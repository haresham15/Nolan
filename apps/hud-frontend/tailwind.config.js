/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        jarvis: {
          canvas: "oklch(0.12 0.014 235)",
          surface: "oklch(0.15 0.016 235)",
          panel: "oklch(0.18 0.018 235)",
          card: "oklch(0.22 0.020 235)",
          border: "oklch(0.28 0.022 235)",
          borderSubtle: "oklch(0.22 0.018 235)",
          borderAccent: "oklch(0.55 0.16 235)",
          cyan: {
            DEFAULT: "oklch(0.55 0.16 235)",
            light: "oklch(0.66 0.15 235)",
            glow: "oklch(0.76 0.12 235)",
            dim: "oklch(0.32 0.10 235)",
          },
          gold: {
            DEFAULT: "oklch(0.65 0.15 75)",
            light: "oklch(0.76 0.13 75)",
            dim: "oklch(0.38 0.08 75)",
          },
          tier0: "oklch(0.68 0.17 145)",
          tier1: "oklch(0.64 0.16 240)",
          tier2: "oklch(0.72 0.16 70)",
          tier3: "oklch(0.62 0.22 25)",
          orange: {
            DEFAULT: "#FF8A3D",
            dim: "rgba(255, 138, 61, 0.15)",
            border: "rgba(255, 138, 61, 0.35)",
          },
          green: {
            DEFAULT: "#34D399",
            dim: "rgba(52, 211, 153, 0.15)",
          },
          amber: {
            DEFAULT: "#FBBF24",
            dim: "rgba(251, 191, 36, 0.15)",
          },
          red: {
            DEFAULT: "#FB7185",
            dim: "rgba(251, 113, 133, 0.15)",
          },
          textPrimary: "#E7EDF5",
          textMuted: "#91A0B2",
          void: "#06080C",
          chassis: "#0D1117",
          hardware: "#121721",
          arc: "#00E5FF",
          ember: "#FF4D1C",
          volt: "#D9FF00",
          cobalt: "#2563EB",
          kelvinWarm: "#FF9E3D",
        },
      },
      fontFamily: {
        display: ["Space Grotesk", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
        body: ["Plus Jakarta Sans", "sans-serif"],
      },
    },
  },
  plugins: [],
};
