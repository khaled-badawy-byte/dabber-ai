/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        ink: { DEFAULT: "#0B0F19", soft: "#1A1F2E" },
        brand: { DEFAULT: "#4F8EF7", violet: "#7C5CFC", cyan: "#06B6D4" },
        muted: "#A7B2C5",
      },
      fontFamily: {
        sans: ["Cairo", "Tajawal", "system-ui", "sans-serif"],
      },
      boxShadow: { card: "0 8px 24px rgba(0,0,0,.35)" },
    },
  },
  plugins: [],
};
