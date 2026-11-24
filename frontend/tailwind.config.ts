import { heroui } from "@heroui/react";
import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./index.html",
    "./src/**/*.{ts,tsx}",
    // HeroUI component styles (npm may install the theme at the top level or nested inside @heroui/react)
    "./node_modules/@heroui/theme/dist/**/*.{js,mjs}",
    "./node_modules/@heroui/react/node_modules/@heroui/theme/dist/**/*.{js,mjs}",
  ],
  darkMode: "class",
  plugins: [
    heroui({
      defaultTheme: "light",
      themes: {
        light: {
          colors: {
            background: "#F4F6F9",
            foreground: "#14181F",
            primary: { DEFAULT: "#1D4ED8", foreground: "#FFFFFF" },
            focus: "#1D4ED8",
          },
        },
      },
    }),
  ],
};

export default config;
