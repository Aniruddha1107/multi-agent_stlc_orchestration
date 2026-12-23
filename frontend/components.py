"""Reusable UI components for the Agentify Streamlit review workspace."""

from __future__ import annotations

import difflib
import json
from typing import Any, Dict, List, Optional

import streamlit as st


# ---------------------------------------------------------------------------
# Status badges
# ---------------------------------------------------------------------------

STATUS_COLORS = {
    "draft": "#6c757d",          # gray
    "validating": "#17a2b8",     # info teal
    "needs_human_review": "#ffc107",  # warning yellow
    "approved": "#28a745",       # success green
    "rejected": "#dc3545",       # danger red
    "blocked": "#6f42c1",        # purple
    "stale": "#fd7e14",          # orange
}


def status_badge(status: Optional[str]) -> None:
    """Render a colored pill badge for an artifact review state."""
    status = status or "draft"
    color = STATUS_COLORS.get(status, "#6c757d")
    label = status.replace("_", " ").title()
    st.markdown(
        f"""
        <span style="
            display:inline-block;
            padding: 2px 10px;
            border-radius: 12px;
            background: {color};
            color: #fff;
            font-size: 0.8rem;
            font-weight: 600;
            letter-spacing: 0.3px;
            text-transform: uppercase;
        ">{label}</span>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Diff display
# ---------------------------------------------------------------------------

def _format_value(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False)
    return str(value)


def version_diff(current_data: Dict[str, Any], target_data: Dict[str, Any]) -> str:
    """Return a unified diff string between two artifact data blobs."""
    current_lines = _format_value(current_data).splitlines(keepends=True)
    target_lines = _format_value(target_data).splitlines(keepends=True)
    diff = difflib.unified_diff(
        target_lines,
        current_lines,
        fromfile="previous version",
        tofile="current version",
        lineterm="",
    )
    return "".join(diff) if list(diff) else "No differences."


def render_diff(diff_text: str) -> None:
    """Render a unified diff with syntax highlighting."""
    if not diff_text or diff_text == "No differences.":
        st.info("No differences between the selected versions.")
        return

    added = []
    removed = []
    context = []
    for line in diff_text.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            added.append(line[1:])
        elif line.startswith("-") and not line.startswith("---"):
            removed.append(line[1:])
        else:
            context.append(line)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Removed**")
        if removed:
            for line in removed:
                st.markdown(f'<span style="color:#dc3545">- {line}</span>', unsafe_allow_html=True)
        else:
            st.caption("None")
    with col2:
        st.markdown("**Added**")
        if added:
            for line in added:
                st.markdown(f'<span style="color:#28a745">+ {line}</span>', unsafe_allow_html=True)
        else:
            st.caption("None")

    st.markdown("**Unified diff**")
    st.code(diff_text, language="diff")


# ---------------------------------------------------------------------------
# Artifact content preview
# ---------------------------------------------------------------------------

def render_artifact_content(data: Any) -> None:
    """Render artifact JSON content in a readable, copyable block."""
    st.code(
        json.dumps(data, indent=2, ensure_ascii=False),
        language="json",
    )


# ---------------------------------------------------------------------------
# Page-level helpers
# ---------------------------------------------------------------------------

def show_error(message: str, detail: Optional[str] = None) -> None:
    st.error(message)
    if detail:
        with st.expander("Details"):
            st.text(detail)


def show_success(message: str) -> None:
    st.success(message)
