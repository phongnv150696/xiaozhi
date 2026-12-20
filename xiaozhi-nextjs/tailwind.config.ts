import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        // Glassmorphism Palette
        primary: "#6366f1",
        "primary-light": "#818cf8",
        "primary-dark": "#4f46e5",
        "primary-dim": "#4f46e5",
        secondary: "#8b5cf6",
        tertiary: "#06b6d4",
        accent: "#06b6d4",
        
        // Glass Surfaces
        glass: "rgba(255, 255, 255, 0.05)",
        "glass-light": "rgba(255, 255, 255, 0.1)",
        "glass-lighter": "rgba(255, 255, 255, 0.15)",
        
        // Background
        background: "hsl(var(--background))",
        "background-light": "hsl(var(--background-light))",
        "background-lighter": "hsl(var(--background-lighter))",

        // Surface tokens
        surface: "hsl(var(--surface))",
        "surface-container-low": "hsl(var(--surface-container-low))",
        "surface-container": "hsl(var(--surface-container))",
        "surface-container-high": "hsl(var(--surface-container-high))",
        "surface-container-highest": "hsl(var(--surface-container-highest))",

        // Semantic text/surface tokens
        "on-surface": "hsl(var(--on-surface))",
        "on-surface-variant": "hsl(var(--on-surface-variant))",
        outline: "hsl(var(--outline))",
        "outline-variant": "hsl(var(--outline-variant))",
        
        // Text Colors
        text: "hsl(var(--text))",
        "text-secondary": "hsl(var(--text-secondary))",
        "text-muted": "hsl(var(--text-muted))",
        
        // Status Colors
        success: "#10b981",
        "success-container": "#064e3b",
        warning: "#f59e0b",
        error: "#ef4444",
        "error-container": "#7f1d1d",
        info: "#3b82f6",
      },
      borderRadius: {
        DEFAULT: "0.75rem",
        lg: "1rem",
        xl: "1.25rem",
        "2xl": "1.5rem",
        "3xl": "2rem",
        full: "9999px",
      },
      fontFamily: {
        headline: ["var(--font-mono)", "monospace"],
        body: ["var(--font-inter)", "sans-serif"],
        mono: ["var(--font-mono)", "monospace"],
        label: ["var(--font-mono)", "monospace"],
      },
      fontSize: {
        "display-large": ["3.5rem", { lineHeight: "1.1", letterSpacing: "-0.02em", fontWeight: "900" }],
        "display-medium": ["2.8rem", { lineHeight: "1.2", letterSpacing: "-0.02em", fontWeight: "800" }],
        "headline-large": ["2rem", { lineHeight: "1.3", letterSpacing: "-0.01em", fontWeight: "700" }],
        "title-large": ["1.375rem", { lineHeight: "1.4", fontWeight: "600" }],
        "title-medium": ["1.125rem", { lineHeight: "1.4", letterSpacing: "-0.02em", fontWeight: "600" }],
        "title-small": ["0.875rem", { lineHeight: "1.4", fontWeight: "600" }],
        "body-large": ["1rem", { lineHeight: "1.6", fontWeight: "400" }],
        "body-medium": ["0.875rem", { lineHeight: "1.6", fontWeight: "400" }],
        "body-small": ["0.75rem", { lineHeight: "1.5", fontWeight: "400" }],
        "label-large": ["0.875rem", { lineHeight: "1.4", letterSpacing: "0.01em", fontWeight: "500" }],
        "label-medium": ["0.75rem", { lineHeight: "1.4", letterSpacing: "0.02em", fontWeight: "500" }],
        "label-small": ["0.6875rem", { lineHeight: "1.3", letterSpacing: "0.05em", fontWeight: "500" }],
      },
      boxShadow: {
        "glass": "0 8px 32px 0 rgba(0, 0, 0, 0.37)",
        "glass-lg": "0 15px 40px 0 rgba(0, 0, 0, 0.5)",
        "glass-xl": "0 20px 60px 0 rgba(0, 0, 0, 0.6)",
        "inner-glow": "inset 0 1px 0 0 rgba(255, 255, 255, 0.1)",
        "neumorphic": "20px 20px 60px #0a0f1a, -20px -20px 60px #14213a",
        "neumorphic-inset": "inset 5px 5px 10px #0a0f1a, inset -5px -5px 10px #14213a",
      },
      backdropBlur: {
        glass: "16px",
        "glass-lg": "24px",
        "glass-xl": "40px",
      },
      backgroundImage: {
        "gradient-radial": "radial-gradient(var(--tw-gradient-stops))",
        "gradient-mesh": "linear-gradient(135deg, rgba(99, 102, 241, 0.1) 0%, rgba(139, 92, 246, 0.1) 100%)",
      },
    },
  },
  plugins: [],
};

export default config;
