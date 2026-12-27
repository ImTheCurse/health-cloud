// Light or dark: the choice, remembered by this browser, and what it comes to.
// index.html applies the same rule before the first paint; keep the two alike.

import { useSyncExternalStore } from "react";

export const THEME_CHOICES = ["light", "dark", "system"];

const KEY = "health-cloud-theme";
const SYSTEM_DARK = window.matchMedia("(prefers-color-scheme: dark)");
const listeners = new Set();

function readChoice() {
  try {
    const stored = window.localStorage.getItem(KEY);
    return THEME_CHOICES.includes(stored) ? stored : "system";
  } catch {
    // Storage can be blocked; the choice then lasts until the page closes.
    return "system";
  }
}

let choice = readChoice();

function isDark() {
  return choice === "system" ? SYSTEM_DARK.matches : choice === "dark";
}

function apply() {
  document.documentElement.dataset.theme = isDark() ? "dark" : "light";
  for (const listener of listeners) listener();
}

SYSTEM_DARK.addEventListener("change", apply);
// Another tab changed it.
window.addEventListener("storage", (event) => {
  if (event.key !== KEY && event.key !== null) return;
  choice = readChoice();
  apply();
});
apply();

export function setThemeChoice(next) {
  choice = next;
  try {
    window.localStorage.setItem(KEY, next);
  } catch {
    // As above.
  }
  apply();
}

function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useThemeChoice() {
  return useSyncExternalStore(subscribe, () => choice);
}

export function useDarkMode() {
  return useSyncExternalStore(subscribe, isDark);
}

/** Which way a heatmap's one hue runs, for its note. */
export function useShadeWord() {
  return useDarkMode() ? "brighter" : "darker";
}
