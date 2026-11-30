/**
 * theme-script.ts — Server-safe part of the light/dark theme (no React).
 * THEME_SCRIPT runs in <head> before first paint, so there is no flash of
 * the wrong theme. The React side lives in hooks/use-theme.ts.
 */

export type Theme = "light" | "dark";

export const THEME_STORAGE_KEY = "sankalan-theme";

export const THEME_SCRIPT = `(function(){try{var t=localStorage.getItem(${JSON.stringify(THEME_STORAGE_KEY)});var d=t?t==="dark":window.matchMedia("(prefers-color-scheme: dark)").matches;document.documentElement.classList.toggle("dark",d)}catch(e){}})()`;
