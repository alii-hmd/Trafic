"""Reusable Streamlit UI components for the evidence dashboard."""

from __future__ import annotations

from typing import Iterable, Sequence

import pandas as pd
import streamlit as st

from app_core.citations import CITATION_BY_KEY, CITATIONS, markdown_link
from app_core.results import RunRecord, run_status


def page_header(
    title: str,
    subtitle: str,
    icon: str,
    badges: Sequence[tuple[str, str]] = (),
) -> None:
    """Render the shared page title, subtitle, and status badges."""
    with st.container(horizontal=True, vertical_alignment="center", wrap=True):
        st.title(title, icon=f":material/{icon}:", anchor=False)
        for label, color in badges:
            st.badge(label, color=color)  # type: ignore[arg-type]
    st.caption(subtitle)


def section_card(title: str, caption: str | None = None) -> st.container:
    """Open a bordered card with a consistent header."""
    container = st.container(border=True)
    with container:
        st.markdown(f"**{title}**")
        if caption:
            st.caption(caption)
    return container


def status_badge(record: RunRecord) -> None:
    """Render the evidence tier of one run."""
    label, color = run_status(record)
    st.badge(label, color=color, icon=":material/verified:", help="See provenance checks below.")  # type: ignore[arg-type]


def citation_line(*keys: str) -> None:
    """Render one compact source line."""
    st.caption("Sources: " + " · ".join(markdown_link(key) for key in keys))


def citation_table(keys: Iterable[str] | None = None) -> pd.DataFrame:
    """Return a display table for the selected citations."""
    selected = list(keys) if keys is not None else [item.key for item in CITATIONS]
    return pd.DataFrame(
        [
            {
                "Key": CITATION_BY_KEY[key].key,
                "Author(s)": CITATION_BY_KEY[key].authors,
                "Year": CITATION_BY_KEY[key].year,
                "Title": CITATION_BY_KEY[key].title,
                "Venue": CITATION_BY_KEY[key].venue,
                "Supports": CITATION_BY_KEY[key].supports,
                "Link": CITATION_BY_KEY[key].url,
            }
            for key in selected
        ]
    )


def line_chart(
    frame: pd.DataFrame,
    *,
    y_label: str,
    alt: str,
    height: int = 300,
    cumulative: bool = False,
) -> None:
    """Render a themed ECharts multi-series time chart."""
    if frame.empty:
        st.info("No steps.csv rows are available for this selection.")
        return
    data = frame.copy()
    for column in data.columns:
        if column != "time_s":
            data[column] = pd.to_numeric(data[column], errors="coerce")
            if cumulative:
                data[column] = data[column].cumsum()
    series = [
        {
            "type": "line",
            "name": str(column),
            "showSymbol": False,
            "encode": {"x": "time_s", "y": str(column)},
        }
        for column in data.columns
        if column != "time_s"
    ]
    option: dict[str, object] = {
        "legend": {},
        "tooltip": {"trigger": "axis"},
        "grid": {"left": 56, "right": 20, "top": 44, "bottom": 56},
        "xAxis": {"type": "value", "name": "Simulation time (s)", "nameLocation": "middle", "nameGap": 28},
        "yAxis": {"type": "value", "name": y_label},
        "dataset": {"source": data},
        "series": series,
        "dataZoom": [{"type": "inside"}, {"type": "slider", "height": 18, "bottom": 6}],
    }
    st.echarts_chart(option, height=height, alt=alt)


def bar_chart(
    frame: pd.DataFrame,
    *,
    category: str,
    value: str,
    alt: str,
    height: int = 300,
) -> None:
    """Render an ECharts horizontal bar chart from a summary table."""
    if frame.empty:
        st.info("No rows available for this chart.")
        return
    data = frame[[category, value]].copy()
    data[category] = data[category].astype(str)
    data[value] = pd.to_numeric(data[value], errors="coerce")
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis"},
            "grid": {"left": 120, "right": 24, "top": 20, "bottom": 40},
            "xAxis": {"type": "value"},
            "yAxis": {"type": "category", "data": data[category].tolist()},
            "dataset": {"source": data},
            "series": [
                {
                    "type": "bar",
                    "encode": {"x": value, "y": category},
                    "label": {"show": True, "position": "right"},
                }
            ],
        },
        height=max(height, 60 + 24 * len(data)),
        alt=alt,
    )


def dataframe(frame: pd.DataFrame, *, alt: str, hide_index: bool = True, height: int | None = None) -> None:
    """Render an accessible interactive table."""
    if frame.empty:
        st.info("No rows available.")
        return
    kwargs: dict[str, object] = {"alt": alt, "hide_index": hide_index}
    if height is not None:
        kwargs["height"] = height
    st.dataframe(frame, **kwargs)


def diagram(body: str, alt: str) -> None:
    """Render themed Mermaid architecture/flow diagrams."""
    st.mermaid_chart(body, alt=alt)


def json_download(payload: str, *, label: str, file_name: str, key: str) -> None:
    """Offer a JSON artifact download."""
    st.download_button(label=label, data=payload, file_name=file_name, mime="application/json", key=key)


def info_note(text: str) -> None:
    """Render a short methodological note."""
    with st.container(border=True):
        st.markdown(f":material/info: {text}")
