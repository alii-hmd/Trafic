"""Gap-out actuated-control page."""

import streamlit as st

from app_core.method_ui import render_method_page
from app_core.ui import diagram

render_method_page("gapout")

with st.expander("Decision order"):
    diagram(
        """
        flowchart TD
            A[Green elapsed e and extension remaining r] --> B{e < min green?}
            B -->|yes| K[Keep green]
            B -->|no| C{e >= max green?}
            C -->|yes| M[Max out]
            C -->|no| D{r <= 0?}
            D -->|yes| G[Gap out]
            D -->|no| K
        """,
        "Gap-out decision order: minimum green is protected, maximum green forces a switch, and an expired passage gap ends green",
    )
