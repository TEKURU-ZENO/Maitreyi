import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./hooks/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        obsidian: "#07090E",
        panel: "#0E121B",
        surface: "#151B28",
        borderSubtle: "#222B3E",
        accent: "#6366F1",
        accentCyan: "#22D3EE",
      },
    },
  },
  plugins: [],
};

export default config;
