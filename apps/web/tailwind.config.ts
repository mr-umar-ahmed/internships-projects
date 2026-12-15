import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#ecfdf5",
          500: "#059669",
          600: "#047857",
          900: "#064e3b",
        },
      },
    },
  },
  plugins: [],
};

export default config;
