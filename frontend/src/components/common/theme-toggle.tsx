"use client";

import { Moon, Sun } from "lucide-react";

import { IconButton } from "@/components/common/icon-button";
import { useTheme } from "@/hooks/use-theme";

export function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  return (
    <IconButton label="Toggle light / dark" side="top" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
      {/* CSS picks the icon, so server and client render identical markup */}
      <Sun className="hidden dark:block" />
      <Moon className="dark:hidden" />
    </IconButton>
  );
}
