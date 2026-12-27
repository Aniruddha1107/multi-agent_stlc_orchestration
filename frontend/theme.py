"""Design tokens and page-level styling helpers for the Agentify Streamlit UI.

This module centralizes the visual identity used across the application so
that colors, typography, spacing and component styles stay consistent.
No Node.js or external frontend tooling is involved; everything is plain
Python + Streamlit.
"""

from __future__ import annotations

import streamlit as st

# ---------------------------------------------------------------------------
# Color tokens
# ---------------------------------------------------------------------------
COLORS = {
    "primary": "#2563EB",
    "primary_dark": "#1D4ED8",
    "primary_light": "#DBEAFE",
    "secondary": "#0F172A",
    "surface": "#FFFFFF",
    "surface_alt": "#F8FAFC",
    "border": "#E2E8F0",
    "text": "#0F172A",
    "text_muted": "#64748B",
    "success": "#16A34A",
    "warning": "#D97706",
    "danger": "#DC2626",
    "info": "#0EA5E9",
    "purple": "#7C3AED",
}

STATUS_COLORS = {
    "draft": "#64748B",
    "validating": "#0EA5E9",
    "needs_human_review": "#D97706",
    "approved": "#16A34A",
    "rejected": "#DC2626",
    "blocked": "#7C3AED",
    "stale": "#EA580C",
}

# ---------------------------------------------------------------------------
# Spacing / radius
# ---------------------------------------------------------------------------
SPACING = {
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 24,
    "xxl": 32,
}

RADIUS = {
    "sm": 6,
    "md": 8,
    "lg": 12,
    "pill": 999,
}

# ---------------------------------------------------------------------------
# Typography
# ---------------------------------------------------------------------------
FONT_STACK = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'


def inject_global_styles() -> None:
    """Inject the global design-system CSS into the Streamlit page."""
    st.markdown(
        f"""
        <style>
        :root {{
            --ag-primary: {COLORS["primary"]};
            --ag-primary-dark: {COLORS["primary_dark"]};
            --ag-primary-light: {COLORS["primary_light"]};
            --ag-secondary: {COLORS["secondary"]};
            --ag-surface: {COLORS["surface"]};
            --ag-surface-alt: {COLORS["surface_alt"]};
            --ag-border: {COLORS["border"]};
            --ag-text: {COLORS["text"]};
            --ag-text-muted: {COLORS["text_muted"]};
            --ag-success: {COLORS["success"]};
            --ag-warning: {COLORS["warning"]};
            --ag-danger: {COLORS["danger"]};
            --ag-info: {COLORS["info"]};
            --ag-purple: {COLORS["purple"]};
            --ag-radius-sm: {RADIUS["sm"]}px;
            --ag-radius-md: {RADIUS["md"]}px;
            --ag-radius-lg: {RADIUS["lg"]}px;
        }}

        html, body, [class*="css"] {{
            font-family: {FONT_STACK};
            color: var(--ag-text);
        }}

        .main .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2rem;
            max-width: 1400px;
        }}

        h1, h2, h3, h4 {{
            color: var(--ag-secondary);
            font-weight: 600;
            letter-spacing: -0.01em;
        }}

        /* Sidebar */
        section[data-testid="stSidebar"] {{
            background: var(--ag-surface-alt);
            border-right: 1px solid var(--ag-border);
        }}
        section[data-testid="stSidebar"] .stButton button {{
            border-radius: var(--ag-radius-sm);
            font-weight: 500;
        }}

        /* Buttons */
        .stButton button {{
            border-radius: var(--ag-radius-sm);
            font-weight: 500;
            transition: all 0.15s ease;
        }}
        .stButton button[kind="primary"] {{
            background: var(--ag-primary);
            border-color: var(--ag-primary);
        }}
        .stButton button[kind="primary"]:hover {{
            background: var(--ag-primary-dark);
            border-color: var(--ag-primary-dark);
        }}

        /* Cards */
        .ag-card {{
            background: var(--ag-surface);
            border: 1px solid var(--ag-border);
            border-radius: var(--ag-radius-lg);
            padding: 16px 20px;
            margin-bottom: 12px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }}
        .ag-card-title {{
            font-size: 0.95rem;
            font-weight: 600;
            color: var(--ag-secondary);
            margin-bottom: 4px;
        }}
        .ag-card-subtitle {{
            font-size: 0.8rem;
            color: var(--ag-text-muted);
        }}

        /* Status badge */
        .ag-badge {{
            display: inline-block;
            padding: 2px 10px;
            border-radius: 999px;
            color: #fff;
            font-size: 0.75rem;
            font-weight: 600;
            letter-spacing: 0.3px;
            text-transform: uppercase;
        }}

        /* Page header */
        .ag-page-header {{
            margin-bottom: 1rem;
        }}
        .ag-page-header h1 {{
            margin-bottom: 0.25rem;
        }}
        .ag-page-header .subtitle {{
            color: var(--ag-text-muted);
            font-size: 0.95rem;
        }}

        /* Metric cards */
        div[data-testid="stMetricValue"] {{
            font-size: 1.6rem;
            color: var(--ag-secondary);
            font-weight: 600;
        }}
        div[data-testid="stMetricLabel"] {{
            color: var(--ag-text-muted);
            font-size: 0.8rem;
            text-transform: uppercase;
            letter-spacing: 0.4px;
        }}

        /* Tabs */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 4px;
        }}
        .stTabs [data-baseweb="tab"] {{
            border-radius: var(--ag-radius-sm);
            padding: 8px 14px;
        }}

        /* Divider spacing */
        hr {{
            border-color: var(--ag-border);
        }}

        /* Code blocks */
        .stCodeBlock {{
            border-radius: var(--ag-radius-md);
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def status_color(status: str | None) -> str:
    return STATUS_COLORS.get(status or "draft", "#64748B")


def render_page_header(title: str, subtitle: str | None = None, icon: str | None = None) -> None:
    """Render a consistent page header block."""
    heading = f"{icon} {title}" if icon else title
    st.markdown(
        f"""
        <div class="ag-page-header">
            <h1>{heading}</h1>
            {f'<div class="subtitle">{subtitle}</div>' if subtitle else ''}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_card(title: str, subtitle: str | None = None, body: str | None = None) -> None:
    """Render a simple reusable card."""
    st.markdown(
        f"""
        <div class="ag-card">
            <div class="ag-card-title">{title}</div>
            {f'<div class="ag-card-subtitle">{subtitle}</div>' if subtitle else ''}
            {f'<div style="margin-top:8px;">{body}</div>' if body else ''}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status_badge(status: str | None) -> None:
    """Render a colored status pill badge."""
    status = status or "draft"
    color = status_color(status)
    label = status.replace("_", " ").title()
    st.markdown(
        f'<span class="ag-badge" style="background:{color};">{label}</span>',
        unsafe_allow_html=True,
    )