import { ref } from "vue";

const STORAGE_KEY = "sentinel-dark";

export const isDark = ref(false);

function applyTheme(dark: boolean): void {
  document.documentElement.classList.toggle("dark", dark);
  document.documentElement.style.colorScheme = dark ? "dark" : "light";
}

export function initTheme(): void {
  isDark.value = localStorage.getItem(STORAGE_KEY) === "1";
  applyTheme(isDark.value);
}

export function toggleDark(): void {
  isDark.value = !isDark.value;
  localStorage.setItem(STORAGE_KEY, isDark.value ? "1" : "0");
  applyTheme(isDark.value);
}