import type { Config } from "tailwindcss";

/**
 * Custom palette and type. Intentionally restrained: paper-cream background,
 * ink text, one warm red rule for the masthead, plus data-coloured greens/reds
 * used only on numbers. No purple/cyan gradient accents.
 */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        // Body/UI: Inter variable. Editorial prose: Newsreader (serif).
        // Numbers: JetBrains Mono with tabular figures.
        sans: ['"Inter"', "ui-sans-serif", "system-ui", "sans-serif"],
        serif: ['"Newsreader"', "Georgia", "ui-serif", "serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        paper: {
          DEFAULT: "#F7F4ED",
          dim: "#EFEBE1",
        },
        ink: {
          DEFAULT: "#101113",
          soft: "#1f2227",
          muted: "#6b6f78",
          faint: "#a7aab1",
        },
        rule: "#1f2227",
        // The only chrome accent — a deep ink red used for the masthead rule.
        masthead: "#962d22",
        // Data colours, deliberately not vivid.
        gain: "#1f7a4d",
        loss: "#a8201a",
      },
      letterSpacing: {
        tightest: "-0.04em",
      },
      maxWidth: {
        brief: "44rem",
      },
      fontSize: {
        // Editorial scale
        hairline: ["0.68rem", { lineHeight: "1rem", letterSpacing: "0.14em" }],
      },
    },
  },
  plugins: [],
} satisfies Config;
