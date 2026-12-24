import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-vn-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-vn-mono)", "ui-monospace", "monospace"],
      },
      colors: {
        canvas: "var(--bg-canvas)",
        app: "var(--bg-app)",
        surface: "var(--bg-surface)",
        subtle: "var(--bg-subtle)",
        hairline: "var(--border-hairline)",
        strong: "var(--border-strong)",
        ink: "var(--text-primary)",
        secondary: "var(--text-secondary)",
        muted: "var(--text-muted)",
        accent: "var(--accent-primary)",
        "accent-hover": "var(--accent-primary-hover)",
        "accent-fg": "var(--accent-fg)",
        "status-ok": "var(--status-ok)",
        "status-err": "var(--status-err)",
      },
    },
  },
  plugins: [],
};

export default config;
