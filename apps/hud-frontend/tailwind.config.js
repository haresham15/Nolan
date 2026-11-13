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
