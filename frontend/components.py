"""Reusable UI components for the Agentify Streamlit review workspace."""

from __future__ import annotations

import difflib
import json
from typing import Any, Dict, List, Optional

import streamlit as st

from frontend.theme import STATUS_COLORS, render_status_badge as _theme_status_badge


# ---------------------------------------------------------------------------
# Status badges
# ---------------------------------------------------------------------------

def status_badge(status: Optional[str]) -> None:
    """Render a colored pill badge for an artifact review state."""
    _theme_status_badge(status)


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
    """Render artifact content in a readable, copyable block.

    Source-code artifacts (script_content containing Python) are rendered
    with Python syntax highlighting. Structured data (dicts/lists) is shown
    as indented JSON. Plain-text content is shown without the JSON quotes.
    """
    if isinstance(data, dict):
        # Detect source-code artifacts
        script_content = data.get("script_content")
        if isinstance(script_content, str) and script_content.strip():
            st.code(script_content, language="python")
            # Show traceability / metadata if present
            if data.get("script_path"):
                st.caption(f"Script path: {data['script_path']}")
            if data.get("checksum"):
                st.caption(f"Checksum: {data['checksum']}")
            return
        # Detect report content (markdown/html)
        content = data.get("content")
        fmt = str(data.get("format", "")).lower()
        if isinstance(content, str) and content.strip() and fmt in ("markdown", "md"):
            st.markdown(content)
            return
        if isinstance(content, str) and content.strip() and fmt in ("html",):
            st.components.v1.html(content, height=400, scrolling=True)
            return
        st.code(json.dumps(data, indent=2, ensure_ascii=False), language="json")
        return

    if isinstance(data, list):
        st.code(json.dumps(data, indent=2, ensure_ascii=False), language="json")
        return

    text = "" if data is None else str(data)
    if not text:
        st.info("This item has no content to display yet.")
        return

    st.code(text, language="text")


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
