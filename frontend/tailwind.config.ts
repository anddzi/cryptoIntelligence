import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        terminal: {
          bg: "#0a0e16",
          panel: "#111827",
          raise: "#16203300", // reserved
          border: "#233049",
          accent: "#38bdf8",
        },
        ink: {
          900: "#0a0e16",
          800: "#101724",
          700: "#16213a",
        },
        signal: {
          good: "#34d399",
          info: "#38bdf8",
          watch: "#fbbf24",
          risk: "#fb923c",
          bad: "#f87171",
        },
      },
      fontSize: {
        base: ["16px", "1.6"],
      },
      borderRadius: {
        xl: "0.875rem",
      },
    },
  },
  plugins: [],
};
export default config;
