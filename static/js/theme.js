/**
 * Theme toggle — switches between light and dark mode.
 * Persists the choice in localStorage so it survives page reloads.
 */

const STORAGE_KEY = "pdf-summarizer-theme";

function getStoredTheme() {
    try {
        return localStorage.getItem(STORAGE_KEY);
    } catch {
        return null;
    }
}

function setTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    try {
        localStorage.setItem(STORAGE_KEY, theme);
    } catch {
        // storage unavailable — visual toggle still works
    }
    updateToggleIcon(theme);
}

function updateToggleIcon(theme) {
    document.querySelectorAll(".theme-toggle").forEach((btn) => {
        // Sun for dark mode (click to go light), moon for light mode (click to go dark)
        btn.textContent = theme === "dark" ? "☀️" : "🌙";
        btn.setAttribute("aria-label", theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
    });
}

function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    setTheme(current === "dark" ? "light" : "dark");
}

// Apply saved theme on load (before paint)
const saved = getStoredTheme();
if (saved) {
    setTheme(saved);
} else {
    // Default to light; respect OS preference if dark
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    setTheme(prefersDark ? "dark" : "light");
}

// Bind all toggle buttons on the page
document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".theme-toggle").forEach((btn) => {
        btn.addEventListener("click", toggleTheme);
    });
    updateToggleIcon(document.documentElement.getAttribute("data-theme") || "light");
});
