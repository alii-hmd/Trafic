"""Webster fixed-time controls."""

from app_core.method_ui import render_method_page
from app_core.ui import info_note

render_method_page("webster")

info_note(
    "Fallbacks in src/controllers/webster.py cover saturated flow, zero demand, a clipped cycle, "
    "and minimum-green violations. The controller prints the selected fallback reason during a run."
)
