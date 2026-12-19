/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#DCE5E0",
        surface: "#EBF1ED",
        recessed: "#CFDAD4",
        hairline: "#B6C6BE",
        ink: "#162C25",
        muted: "#456258",
        emerald: "#116A52",
        plum: "#7A2E5D",
        ochre: "#8F6A10",
        garnet: "#A1263B",
      },
      fontFamily: {
        display: ['"Space Grotesk"', "system-ui", "sans-serif"],
        sans: ['"Plus Jakarta Sans"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(22, 44, 37, 0.05), 0 8px 24px -12px rgba(22, 44, 37, 0.12)",
        drawer: "-12px 0 36px -8px rgba(22, 44, 37, 0.18)",
      },
    },
  },
  plugins: [],
};
