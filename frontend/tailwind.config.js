/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        civic: {
          canvas: "#FFFFFF",
          surface: "#F8FAFC",
          border: "#E2E8F0",
          navy: "#1B365D",
          teal: "#0F766E",
          amber: "#D97706",
          crimson: "#DC2626",
        },
      },
      fontFamily: {
        heading: ["Space Grotesk", "sans-serif"],
        sans: ["Inter", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
    },
  },
  plugins: [],
};
