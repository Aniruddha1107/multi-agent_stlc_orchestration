"""Tests for Phase 3A design system and navigation helpers."""

from __future__ import annotations

import streamlit as st
import pytest

from frontend.theme import (
    COLORS,
    STATUS_COLORS,
    SPACING,
    RADIUS,
    FONT_STACK,
    inject_global_styles,
    status_color,
    render_page_header,
    render_card,
    render_status_badge,
)


def test_color_tokens_present():
    assert "primary" in COLORS
    assert "success" in COLORS
    assert "danger" in COLORS
    for status in ("draft", "approved", "rejected", "blocked", "stale"):
        assert status in STATUS_COLORS


def test_status_color_fallback():
    assert status_color(None) == "#64748B"
    assert status_color("approved") == STATUS_COLORS["approved"]
    assert status_color("unknown_status") == "#64748B"


def test_spacing_and_radius_tokens():
    assert SPACING["md"] == 12
    assert RADIUS["pill"] == 999
    assert isinstance(FONT_STACK, str) and "Segoe UI" in FONT_STACK


def test_inject_global_styles_calls_markdown(monkeypatch):
    calls = []

    def fake_markdown(*args, **kwargs):
        calls.append((args, kwargs))

    monkeypatch.setattr(st, "markdown", fake_markdown)
    inject_global_styles()
    assert len(calls) == 1
    assert "unsafe_allow_html" in calls[0][1]
    html = calls[0][0][0]
    assert "--ag-primary" in html
    assert "ag-card" in html


def test_render_page_header(monkeypatch):
    calls = []

    def fake_markdown(html, **kwargs):
        calls.append(html)

    monkeypatch.setattr(st, "markdown", fake_markdown)
    render_page_header("Title", "Subtitle", icon="📂")
    assert calls
    assert "Title" in calls[0]
    assert "Subtitle" in calls[0]


def test_render_card(monkeypatch):
    calls = []

    def fake_markdown(html, **kwargs):
        calls.append(html)

    monkeypatch.setattr(st, "markdown", fake_markdown)
    render_card("Card Title", subtitle="Sub", body="Body text")
    assert calls
    assert "Card Title" in calls[0]
    assert "Sub" in calls[0]
    assert "Body text" in calls[0]


def test_render_status_badge(monkeypatch):
    calls = []

    def fake_markdown(html, **kwargs):
        calls.append(html)

    monkeypatch.setattr(st, "markdown", fake_markdown)
    render_status_badge("approved")
    assert calls
    assert "Approved" in calls[0]
    assert STATUS_COLORS["approved"] in calls[0]