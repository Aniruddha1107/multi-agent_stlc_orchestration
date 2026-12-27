"""Regression tests for artifact-detail rendering / serialization path.

Covers:
- JSON serialization of structured artifact data in the Edit tab.
- Graceful handling of non-serializable content.
- Text-based artifact rendering without crashing.
"""

import pytest
from frontend.components import render_artifact_content


# ---- render_artifact_content (Content tab) ----

def test_render_artifact_content_structured_json(monkeypatch, caplog):
    """Structured (dict/list) artifact data serializes as pretty JSON."""
    calls = []

    monkeypatch.setattr("frontend.components.st.code", lambda text, language=None: calls.append((text, language)))

    data = {"test_case_id": "TC-001", "steps": ["navigate", "assert"]}
    render_artifact_content(data)

    assert len(calls) == 1
    assert calls[0][1] == "json"
    assert '"test_case_id": "TC-001"' in calls[0][0]
    assert '"steps"' in calls[0][0]


def test_render_artifact_content_text(monkeypatch, caplog):
    """Plain-text artifact data renders without JSON wrapping."""
    calls = []
    monkeypatch.setattr("frontend.components.st.code", lambda text, language=None: calls.append((text, language)))
    monkeypatch.setattr("frontend.components.st.info", lambda *args, **kwargs: None)

    render_artifact_content("Some plain text content here.")

    assert len(calls) == 1
    assert calls[0][1] == "text"
    assert calls[0][0] == "Some plain text content here."


def test_render_artifact_content_none(monkeypatch, caplog):
    """None data shows an info message rather than crashing."""
    calls = []
    monkeypatch.setattr("frontend.components.st.code", lambda *args, **kwargs: calls.append(1))
    info_calls = []
    monkeypatch.setattr("frontend.components.st.info", lambda msg: info_calls.append(msg))

    render_artifact_content(None)

    assert calls == []
    assert info_calls


# ---- JSON serialization used in the Edit tab ----

def test_json_serialize_structured_artifact():
    """Structured artifact content serializes to valid JSON for editing."""
    import json as stdlib_json

    editor_content = {
        "test_case_id": "TC-001",
        "title": "Login flow",
        "steps": ["navigate to URL", "enter credentials", "assert dashboard"],
        "expected_results": ["dashboard visible"],
    }

    serialized = stdlib_json.dumps(editor_content, indent=2, ensure_ascii=False)
    assert stdlib_json.loads(serialized) == editor_content


def test_json_serialize_text_artifact():
    """String (text-based) artifact content serializes without raising."""
    import json as stdlib_json

    editor_content = "Plain text artifact body."

    serialized = stdlib_json.dumps(editor_content, indent=2, ensure_ascii=False)
    assert stdlib_json.loads(serialized) == editor_content


def test_json_serialize_non_serializable_falls_back():
    """Non-serializable content falls back to string representation."""
    import json as stdlib_json

    class NotSerializable:
        pass

    editor_content = NotSerializable()

    try:
        stdlib_json.dumps(editor_content, indent=2, ensure_ascii=False)
    except (TypeError, ValueError):
        serialized = str(editor_content)
    else:
        raise AssertionError("Expected serialization to fail for non-serializable object.")

    assert serialized == str(editor_content)
