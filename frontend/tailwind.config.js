/** @type {import('tailwindcss').Config} */
const v = (name) => `rgb(var(--${name}) / <alpha-value>)`;

export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Outfit Variable"', "ui-sans-serif", "system-ui", "sans-serif"],
        display: ['"Fraunces Variable"', "ui-serif", "Georgia", "serif"],
      },
      colors: {
        // Theme-aware tokens (values live in index.css, light + dark)
        page: v("page"), // page background
        panel: v("panel"), // cards / surfaces
        sunken: v("sunken"), // inputs, wells
        fg: v("fg"), // main text
        muted: v("muted"), // secondary text
        line: v("line"), // borders (use with low opacity)
        accent: v("accent"), // accent text that stays readable in both themes
        // Fixed brand colours
        amberglow: {
          300: "#ffd08a",
          400: "#ffb85c",
          500: "#ff9d3a",
          600: "#f2800f",
        },
        coral: { 400: "#ff8a7a", 500: "#ff6b5b" },
        plum: { 400: "#b58cff", 500: "#9a6bff" },
        mint: { 400: "#6ee7b7", 500: "#34d399" },
      },
      boxShadow: {
        glow: "0 0 40px -8px rgba(255,157,58,0.55)",
        card: "0 20px 50px -24px rgb(var(--shadow) / 0.35)",
      },
      keyframes: {
        float: {
          "0%,100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-8px)" },
        },
        shimmer: { "100%": { transform: "translateX(100%)" } },
        pulseRing: {
          "0%": { transform: "scale(0.9)", opacity: "0.7" },
          "100%": { transform: "scale(1.9)", opacity: "0" },
        },
        drift: {
          "0%,100%": { transform: "translate3d(0,0,0) scale(1)" },
          "50%": { transform: "translate3d(30px,-20px,0) scale(1.08)" },
        },
      },
      animation: {
        float: "float 5s ease-in-out infinite",
        shimmer: "shimmer 1.8s infinite",
        "pulse-ring": "pulseRing 1.8s cubic-bezier(0.2,0.6,0.3,1) infinite",
        drift: "drift 14s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
