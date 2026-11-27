import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eef4ff",
          100: "#dce7fe",
          500: "#3b6ef5",
          600: "#2b56d4",
          700: "#2445a8",
        },
      },
    },
  },
  plugins: [],
};

export default config;
