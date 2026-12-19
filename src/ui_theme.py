"""The UI colour palette, shared by the Streamlit app (CSS variables + Plotly) and the saved figures (matplotlib).
Why one module: results/grid.png must look exactly like the grid in the app, in both themes."""

THEMES = {
    "light": {"bg": "#ffffff", "panel": "#ffffff", "panel-2": "#f0f2f6", "border": "#e0e3ea", "text": "#31333f",
              "muted": "#5c6270", "accent": "#ff4b4b", "accent-soft": "#ffe4e4", "on-accent": "#ffffff",
              "success": "#16794f", "warning": "#9a5b00", "danger": "#c4283b", "violet": "#6247c4", "agent": "#1c6fd1",
              "t-road": "#e4e8ee", "t-grass": "#c8e6c9", "t-mud": "#dcc09a", "t-ford": "#b5d5f2", "t-obstacle": "#36404c",
              "grid-line": "#ffffff", "path": "#1c6fd1", "trail": "rgba(28,111,209,0.35)", "rival": "#d9730d",
              "station": "#b86e00", "stop": "#f2a52e", "stop-done": "#46bd7f", "on-stop": "#15202b",
              "arrow": "rgba(21,32,43,0.55)", "island": "#6247c4"},
    "dark": {"bg": "#0e1117", "panel": "#161b26", "panel-2": "#262730", "border": "#2a3142", "text": "#fafafa",
             "muted": "#a3abbd", "accent": "#ff4b4b", "accent-soft": "#3a1c20", "on-accent": "#ffffff",
             "success": "#3dd68c", "warning": "#ffb870", "danger": "#ff7a7a", "violet": "#a78bfa", "agent": "#4ea8ff",
             "t-road": "#334152", "t-grass": "#1f4a32", "t-mud": "#5e4428", "t-ford": "#1d4670", "t-obstacle": "#020304",
             "grid-line": "#0e1117", "path": "#4ea8ff", "trail": "rgba(78,168,255,0.35)", "rival": "#ff9f43",
             "station": "#f3b950", "stop": "#f39a2b", "stop-done": "#3ed69c", "on-stop": "#0a0f15",
             "arrow": "rgba(229,237,245,0.6)", "island": "#a78bfa"},
}
