/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./sidepanel.html",
    "./src/**/*.{ts,tsx}",
    "../../packages/nolan-orb/src/**/*.{ts,tsx}",
  ],
  theme: { extend: {} },
  plugins: [],
};
