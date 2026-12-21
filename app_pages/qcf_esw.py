"""Planned QCF-ESW page."""

from app_core.method_ui import render_method_page
from app_core.ui import info_note

render_method_page("qcf_esw")

info_note(
    "This page exists for thesis planning only. It has no script, controller module, trained model, "
    "or result artifact, and it is excluded from every comparison and statistics table."
)
