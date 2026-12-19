import type { Config } from "tailwindcss";

/**
 * MAITREYI — "Obsidian & Champagne" luxury design system.
 *
 * The product was built on a decorative indigo + cyan + purple "AI gradient"
 * trio scattered across ~18 files. Rather than touch every call site, we remap
 * those Tailwind scales to a single, considered palette:
 *   indigo → champagne gold   (primary accent)
 *   cyan   → cool platinum     (secondary metallic)
 *   purple → muted plum        (tertiary)
 * and gently desaturate emerald / amber / rose into refined jewel tones so the
 * functional status colors stop reading as neon. The whole app shifts at once.
 */
const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./hooks/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)", "ui-sans-serif", "system-ui", "sans-serif"],
        display: ["var(--font-display)", "Georgia", "Cambria", "serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        // Warm-tinted neutral surfaces (no pure black).
        obsidian: "#0A0908",
        panel: "#131210",
        surface: "#1C1A17",
        borderSubtle: "#2B2823",
        ink: "#0A0908",
        ivory: "#F4EFE4",
        champagne: "#C8A15A",

        // Primary accent — champagne gold (remaps every `indigo-*`).
        indigo: {
          50: "#FBF7EE",
          100: "#F5ECD6",
          200: "#ECD9AC",
          300: "#E0C486",
          400: "#D4B06A",
          500: "#C8A15A",
          600: "#B08641",
          700: "#8C6832",
          800: "#654A24",
          900: "#433017",
          950: "#271C0D",
        },

        // Accent token used by a few components directly.
        accent: "#C8A15A",
        accentCyan: "#9FB2BF",

        // Secondary metallic — cool platinum (remaps every `cyan-*`).
        cyan: {
          50: "#F3F6F8",
          100: "#E5EBEF",
          200: "#CCD8E0",
          300: "#AFC0CC",
          400: "#92A6B4",
          500: "#778C9B",
          600: "#5F7382",
          700: "#485866",
          800: "#333F49",
          900: "#222A31",
          950: "#141A1F",
        },

        // Tertiary — muted plum (remaps every `purple-*`).
        purple: {
          50: "#F7F3F5",
          100: "#EDE2E8",
          200: "#DBC7D2",
          300: "#C6A8B7",
          400: "#AF8A9C",
          500: "#977083",
          600: "#7D586B",
          700: "#614453",
          800: "#46323D",
          900: "#2F2229",
          950: "#1C1319",
        },

        // Success — refined jade (remaps `emerald-*`).
        emerald: {
          50: "#F0F7F2",
          100: "#DBEDE1",
          200: "#B9DAC5",
          300: "#90C3A4",
          400: "#66AA82",
          500: "#4A9068",
          600: "#3A7553",
          700: "#2E5B42",
          800: "#254534",
          900: "#1A3326",
          950: "#0E1F16",
        },

        // Warn — warm honey (remaps `amber-*`).
        amber: {
          50: "#FBF6EA",
          100: "#F6EACB",
          200: "#EED49A",
          300: "#E4BE6C",
          400: "#D9A845",
          500: "#C59232",
          600: "#A1742A",
          700: "#7C5922",
          800: "#5C421C",
          900: "#3F2E15",
          950: "#241A0C",
        },

        // Error — refined garnet (remaps `rose-*`).
        rose: {
          50: "#FBF2F2",
          100: "#F6E0E1",
          200: "#EDC2C4",
          300: "#E0999D",
          400: "#D06F75",
          500: "#BC5157",
          600: "#9F3F45",
          700: "#7E3237",
          800: "#5E272B",
          900: "#401E21",
          950: "#241011",
        },
      },
      borderRadius: {
        "4xl": "2rem",
      },
      boxShadow: {
        // Warm, gold-tinted elevation instead of flat black.
        soft: "0 1px 2px rgba(10,9,8,0.4), 0 8px 24px -12px rgba(10,9,8,0.7)",
        lift: "0 2px 4px rgba(10,9,8,0.45), 0 24px 48px -20px rgba(10,9,8,0.8)",
        gold: "0 10px 40px -12px rgba(200,161,90,0.35)",
        "gold-sm": "0 6px 20px -8px rgba(200,161,90,0.4)",
        inset: "inset 0 1px 0 rgba(244,239,228,0.06)",
      },
      backgroundImage: {
        "gold-sheen":
          "linear-gradient(135deg, #E0C486 0%, #C8A15A 45%, #9C7836 100%)",
        "gold-text":
          "linear-gradient(120deg, #F0DFB4 0%, #D4B06A 40%, #C8A15A 70%, #E0C486 100%)",
        "ambient-glow":
          "radial-gradient(60% 50% at 20% 0%, rgba(200,161,90,0.10) 0%, rgba(200,161,90,0) 60%), radial-gradient(45% 45% at 100% 10%, rgba(159,178,191,0.07) 0%, rgba(159,178,191,0) 55%)",
      },
      letterSpacing: {
        tightest: "-0.045em",
      },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(14px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "fade-in": {
          "0%": { opacity: "0" },
          "100%": { opacity: "1" },
        },
        shimmer: {
          "0%": { backgroundPosition: "200% 0" },
          "100%": { backgroundPosition: "-200% 0" },
        },
        "glow-pulse": {
          "0%, 100%": { opacity: "0.6" },
          "50%": { opacity: "1" },
        },
      },
      animation: {
        "fade-up": "fade-up 0.7s cubic-bezier(0.16,1,0.3,1) both",
        "fade-in": "fade-in 0.6s ease-out both",
        shimmer: "shimmer 6s linear infinite",
        "glow-pulse": "glow-pulse 4s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};

export default config;
