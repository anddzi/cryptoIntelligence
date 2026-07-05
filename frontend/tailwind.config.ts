import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        terminal: {
          bg: "#0b0f17",
          panel: "#121826",
          border: "#1f2937",
          accent: "#38bdf8",
        },
      },
    },
  },
  plugins: [],
};
export default config;
