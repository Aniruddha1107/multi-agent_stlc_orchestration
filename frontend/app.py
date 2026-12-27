"""Agentify Streamlit HITL Review Workspace.

Frontend for the Agentify FastAPI backend. Provides artifact listing,
preview, inline editing, review controls (approve/reject/regenerate),
comments, version history with diffs, and downstream staleness impact.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import json
import streamlit as st

from frontend import api_client
from frontend.components import (
    render_artifact_content,
    render_diff,
    show_error,
    show_success,
    status_badge,
    version_diff,
)
from frontend.theme import inject_global_styles, render_page_header, COLORS

PAGE_TITLE = "Agentify — AI Software Testing & SDLC Workspace"
ARTIFACT_TYPES = ["requirement", "scenario", "test_case", "script"]


# ---------------------------------------------------------------------------
# Page configuration & Custom Styling for Non-Technical Users
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title=PAGE_TITLE,
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_global_styles()

# ---------------------------------------------------------------------------
# Session state defaults
# ---------------------------------------------------------------------------

if "selected_artifact_id" not in st.session_state:
    st.session_state.selected_artifact_id = None
if "view_mode" not in st.session_state:
    st.session_state.view_mode = "dashboard"  # dashboard | list | detail | versions | workflow | executions
if "editor_content" not in st.session_state:
    st.session_state.editor_content = None
if "confirm_action" not in st.session_state:
    st.session_state.confirm_action = None
if "refresh_key" not in st.session_state:
    st.session_state.refresh_key = 0
if "exec_detail_id" not in st.session_state:
    st.session_state.exec_detail_id = None


# ---------------------------------------------------------------------------
# Sidebar navigation
# ---------------------------------------------------------------------------

st.sidebar.markdown("### 🤖 Agentify")
st.sidebar.caption("AI-Powered SDLC & Test Automation Platform")

st.sidebar.divider()
st.sidebar.markdown("**Navigation**")

if st.sidebar.button("📊 Dashboard", use_container_width=True, key="nav_dashboard"):
    st.session_state.selected_artifact_id = None
    st.session_state.view_mode = "dashboard"
    st.session_state.refresh_key += 1

if st.sidebar.button("📂 Artifact Review Hub", use_container_width=True, key="nav_list"):
    st.session_state.selected_artifact_id = None
    st.session_state.view_mode = "list"
    st.session_state.refresh_key += 1

if st.sidebar.button("🚀 End-to-End Workflow", use_container_width=True, key="nav_workflow"):
    st.session_state.selected_artifact_id = None
    st.session_state.view_mode = "workflow"
    st.session_state.refresh_key += 1

if st.sidebar.button("▶️ Test Executions & Reruns", use_container_width=True, key="nav_executions"):
    st.session_state.selected_artifact_id = None
    st.session_state.view_mode = "executions"
    st.session_state.refresh_key += 1

st.sidebar.divider()

# Quick filter
st.sidebar.subheader("Filter by type")
type_filter = st.sidebar.multiselect(
    "Artifact type",
    options=ARTIFACT_TYPES,
    default=[],
    label_visibility="collapsed",
    key="type_filter",
)

st.sidebar.subheader("Filter by review status")
status_filter = st.sidebar.multiselect(
    "Review state",
    options=["draft", "validating", "needs_human_review", "approved", "rejected", "blocked", "stale"],
    default=[],
    label_visibility="collapsed",
    key="status_filter",
)

st.sidebar.divider()
st.sidebar.caption("System Status")
st.sidebar.text_input("Backend API", value=api_client.BASE_URL, key="api_url", disabled=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _filtered_artifacts(artifacts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Apply type and status filters from sidebar."""
    result = artifacts
    if type_filter:
        result = [a for a in result if a.get("type") in type_filter]
    if status_filter:
        result = [a for a in result if a.get("status") in status_filter]
    return result


def _load_artifacts() -> List[Dict[str, Any]]:
    """Fetch artifacts from backend with error handling and response normalization."""
    try:
        result = api_client.list_artifacts()
        if isinstance(result, dict):
            result = result.get("artifacts", result.get("items", []))
        if not isinstance(result, list):
            return []
        return result
    except api_client.AgentifyAPIError as exc:
        show_error("Failed to load artifacts from backend.", str(exc))
        return []
    except Exception as exc:  # network / connection errors
        show_error("Cannot connect to the FastAPI backend.", str(exc))
        return []


def _parse_artifact_data(data: Any) -> Any:
    """Ensure artifact data is JSON-serializable for editing."""
    return data


def _pretty_type(artifact_type: str) -> str:
    """Return a plain-English label for an artifact type."""
    labels = {
        "requirement": "📄 Requirement",
        "scenario": "🧪 Test Scenario",
        "test_case": "✅ Test Case",
        "script": "⚙️ Automation Script",
    }
    return labels.get(artifact_type, artifact_type.replace("_", " ").title())


def _status_help(status: str) -> str:
    """Return a short plain-English explanation for a review status."""
    help_text = {
        "draft": "Just created or edited. Needs review.",
        "validating": "The AI is checking it automatically.",
        "needs_human_review": "A human needs to approve or reject it.",
        "approved": "Reviewed and approved by a human.",
        "rejected": "Rejected during review.",
        "blocked": "Processing is paused — input or review is needed.",
        "stale": "Upstream work changed, so this needs a fresh review.",
    }
    return help_text.get(status, "")


# ---------------------------------------------------------------------------
# Artifact list view
# ---------------------------------------------------------------------------

def _render_artifact_list() -> None:
    render_page_header(
        "Artifact Review Hub",
        "Review, edit, approve, and version the outputs created by Agentify's AI agents. "
        "Every item is reviewed by a human before it moves forward.",
        icon="📂",
    )

    # Connection / empty-state guard
    artifacts = _load_artifacts()
    if not artifacts:
        st.info(
            "**No items yet.** Generate artifacts first — either start an end-to-end workflow "
            "in the *End-to-End Workflow* tab, or ask an individual agent for output."
        )
        with st.expander("What is an artifact?"):
            st.write(
                "An artifact is any document or piece of work produced by the AI — for example, "
                "a requirement, a test scenario, a test case, or an automation script. "
                "Each one has a version number and a review state."
            )
        return

    filtered = _filtered_artifacts(artifacts)

    # Summary metrics
    total = len(artifacts)
    approved = sum(1 for a in artifacts if a.get("status") == "approved")
    pending = sum(
        1 for a in artifacts if a.get("status") in ("needs_human_review", "validating")
    )
    changes_needed = sum(
        1 for a in artifacts if a.get("status") in ("rejected", "blocked", "stale")
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total items", total)
    m2.metric("Approved", approved)
    m3.metric("Waiting for review", pending)
    m4.metric("Needs attention", changes_needed)

    st.divider()

    st.subheader(f"Items ({len(filtered)})")

    if not filtered:
        st.info("No items match the current filters. Adjust the filters in the left sidebar.")
        return

    # Header row
    h_cols = st.columns([1.3, 1.4, 1.3, 1.3, 1.3, 2.4, 1.2])
    for col, label in zip(
        h_cols,
        ["Readable ID", "Type", "Version", "Review state", "Source ID", "Created / Updated", "Action"],
    ):
        col.markdown(f"**{label}**")

    st.divider()

    for artifact in filtered:
        cols = st.columns([1.3, 1.4, 1.3, 1.3, 1.3, 2.4, 1.2])

        rid = artifact.get("readable_id") or artifact["id"][:8]
        cols[0].markdown(f"**{rid}**")
        cols[1].markdown(_pretty_type(artifact.get("type", "—")))
        cols[2].markdown(f"v{artifact.get('version', '—')}")

        status_col = cols[3]
        with status_col:
            status_badge(artifact.get("status"))

        cols[4].markdown(artifact.get("source_id") or "—")
        cols[5].caption(
            f"{str(artifact.get('created_at', ''))[:16]} · "
            f"{str(artifact.get('updated_at', ''))[:16]}"
        )

        detail_key = f"view_{artifact['id']}"
        if cols[6].button("Review", key=detail_key, use_container_width=True):
            st.session_state.selected_artifact_id = artifact["id"]
            st.session_state.view_mode = "detail"
            st.session_state.editor_content = None
            st.rerun()


# ---------------------------------------------------------------------------
# Artifact detail view
# ---------------------------------------------------------------------------

def _render_artifact_detail(artifact_id: str) -> None:
    try:
        artifact = api_client.get_artifact(artifact_id)
    except api_client.AgentifyAPIError as exc:
        show_error("Could not load the item details.", str(exc))
        if st.button("← Back to list", key="back_from_error"):
            st.session_state.selected_artifact_id = None
            st.session_state.view_mode = "list"
            st.rerun()
        return
    except Exception as exc:
        show_error("Cannot connect to the backend.", str(exc))
        return

    rid = artifact.get("readable_id") or artifact["id"]
    st.title(_pretty_type(artifact.get("type", "unknown")))
    st.caption(
        f"Readable ID: {rid} · UUID: {artifact['id']} · Version {artifact.get('version')} · "
        f"Source: {artifact.get('source_id') or '—'}"
    )

    # Back button
    if st.button("← Back to list", key="back_to_list"):
        st.session_state.selected_artifact_id = None
        st.session_state.view_mode = "list"
        st.rerun()

    st.divider()

    # Status banner with plain-English explanation
    status_col, version_col = st.columns([2, 1])
    with status_col:
        st.subheader("Review Status")
        status_badge(artifact.get("status"))
        st.write(f"Current state: **{artifact.get('status', '—').replace('_', ' ').title()}**")
        if artifact.get("status"):
            st.caption(f"{_status_help(artifact.get('status', ''))}")
    with version_col:
        st.metric("Version", artifact.get("version", "—"))

    # What changed (most recent change note)
    if artifact.get("change_description"):
        with st.container():
            st.info(f"**Last change:** {artifact['change_description']}")

    # Tabs: Content | Edit | Review & Comments | Version History | Downstream Impact | Copilot
    tab_content, tab_edit, tab_review, tab_versions, tab_downstream, tab_copilot = st.tabs(
        ["📄 Content", "✏️ Edit", "🔍 Review & Comments", "📚 Version History", "🔗 Downstream Impact", "🤖 Copilot"]
    )

    # ---- Content tab ----
    with tab_content:
        st.subheader("What was created")
        st.info(
            "This is the current content of the item. You can review it, make changes, "
            "or ask the Copilot to suggest edits."
        )
        render_artifact_content(artifact.get("data"))
        if artifact.get("reviewer_info"):
            st.caption(f"Last reviewer: {artifact['reviewer_info']}")

    # ---- Edit tab ----
    with tab_edit:
        st.subheader("Edit Content")
        st.info(
            "Editing creates a **new version** and resets the review state to draft. "
            "Downstream items that depend on this one will be marked stale if it was approved."
        )

        current_data = artifact.get("data", {})
        if st.session_state.editor_content is None:
            st.session_state.editor_content = current_data

        try:
            editor_value = json.dumps(st.session_state.editor_content, indent=2, ensure_ascii=False)
        except (TypeError, ValueError) as exc:
            editor_value = str(st.session_state.editor_content)
            show_error("Could not serialize artifact content for editing.", str(exc))

        edited_json = st.text_area(
            "Item content (JSON)",
            value=editor_value,
            height=400,
            key=f"editor_{artifact_id}",
        )

        col_save, col_cancel = st.columns([1, 1])
        with col_save:
            change_desc = st.text_input(
                "Change description (optional)",
                key=f"change_desc_{artifact_id}",
                placeholder="e.g. Updated expected results for step 3",
            )
            reviewer = st.text_input(
                "Your name / reviewer (optional)",
                key=f"reviewer_edit_{artifact_id}",
                placeholder="QA Lead",
            )
            if st.button("Save as New Version", type="primary", key=f"save_{artifact_id}"):
                try:
                    parsed = json.loads(edited_json)
                except json.JSONDecodeError as exc:
                    show_error("Invalid JSON. Please fix the content before saving.", str(exc))
                else:
                    try:
                        result = api_client.edit_artifact(
                            artifact_id,
                            parsed,
                            change_description=change_desc or None,
                            reviewer_info=reviewer or None,
                        )
                        show_success(
                            f"Saved as version {result.get('version')} — status reset to draft."
                        )
                        if result.get("downstream_stale_artifacts"):
                            st.warning(
                                "Downstream items marked stale: "
                                + ", ".join(result["downstream_stale_artifacts"])
                            )
                        st.session_state.editor_content = None
                        st.session_state.refresh_key += 1
                        st.rerun()
                    except api_client.AgentifyAPIError as exc:
                        show_error("Save failed.", str(exc))
        with col_cancel:
            if st.button("Cancel", key=f"cancel_edit_{artifact_id}"):
                st.session_state.editor_content = None
                st.rerun()

    # ---- Review & Comments tab ----
    with tab_review:
        st.subheader("Review Actions")
        current_status = artifact.get("status", "")

        st.write(f"Current state: **{current_status.replace('_', ' ').title()}**")
        if current_status:
            st.caption(f"{_status_help(current_status)}")

        # Determine available actions based on backend transition rules
        allowed_actions = {
            "draft": ["Submit for review (needs_human_review)"],
            "validating": ["Submit for review (needs_human_review)"],
            "needs_human_review": ["Approve", "Reject", "Request regeneration"],
            "approved": ["Edit (creates new draft)", "Mark stale"],
            "rejected": ["Edit (creates new draft)"],
            "blocked": ["Edit (creates new draft)"],
            "stale": ["Submit for review (needs_human_review)", "Edit (creates new draft)"],
        }

        st.write("Available actions:")
        action_options = allowed_actions.get(current_status, ["Edit (creates new draft)"])

        if current_status in ("approved", "rejected", "blocked"):
            st.info(
                "To approve or reject this item, use the Edit tab to save a new draft version, "
                "then submit it for review again."
            )

        selected_action = st.radio(
            "Choose review action",
            options=action_options,
            key=f"review_action_{artifact_id}",
            label_visibility="collapsed",
        )

        review_comment = st.text_area(
            "Review comment (optional)",
            key=f"review_comment_{artifact_id}",
            placeholder="Explain your decision...",
        )
        reviewer_name = st.text_input(
            "Reviewer name (optional)",
            key=f"reviewer_name_{artifact_id}",
            placeholder="QA Lead",
        )

        # Confirmation step for consequential actions
        is_consequential = any(
            keyword in selected_action.lower()
            for keyword in ["approve", "reject", "regeneration", "stale", "submit for review"]
        )

        if is_consequential and st.session_state.confirm_action != artifact_id:
            if st.button("Confirm Review Action", type="primary", key=f"confirm_review_{artifact_id}"):
                st.session_state.confirm_action = artifact_id
                st.rerun()
        else:
            # Map UI label to backend action
            if selected_action.startswith("Approve"):
                backend_action = "approve"
            elif selected_action.startswith("Reject"):
                backend_action = "reject"
            elif selected_action.startswith("Request regeneration"):
                backend_action = "request_regeneration"
            else:
                backend_action = None

            if backend_action:
                if st.button("Execute Review Action", type="primary", key=f"execute_review_{artifact_id}"):
                    try:
                        result = api_client.review_artifact(
                            artifact_id,
                            backend_action,
                            comment=review_comment or None,
                            reviewer_info=reviewer_name or None,
                        )
                        show_success(f"Artifact status changed to {result.get('status')}.")
                        st.session_state.confirm_action = None
                        st.session_state.refresh_key += 1
                        st.rerun()
                    except api_client.AgentifyAPIError as exc:
                        show_error("Review action failed.", str(exc))
                        st.session_state.confirm_action = None
            else:
                st.info("Use the Edit tab to modify content and create a new draft version.")

        st.divider()
        st.subheader("Review Comments")
        comments = artifact.get("comments", [])
        if comments:
            for comment in comments:
                with st.container():
                    st.markdown(
                        f"**{comment.get('author', 'reviewer')}** · "
                        f"{str(comment.get('created_at', ''))[:16]}"
                    )
                    st.write(comment.get("comment", ""))
                    st.divider()
        else:
            st.caption("No comments yet.")

        st.divider()
        st.subheader("Validation Findings")
        st.info(
            "Validation findings are produced by the backend agents during the "
            "three-generation refinement loop. They are stored on the artifact record "
            "and displayed here when available."
        )
        # The backend get_artifact endpoint does not currently return validation
        # findings explicitly, so we surface what is available.
        if artifact.get("reviewer_info"):
            st.caption(f"Last reviewer: {artifact['reviewer_info']}")
        if artifact.get("change_description"):
            st.caption(f"Last change: {artifact['change_description']}")

    # ---- Version History tab ----
    with tab_versions:
        st.subheader("Version History")
        st.caption(
            "Every time the content is changed, a new version is created. "
            "You can compare any two versions side by side."
        )
        try:
            versions_result = api_client.get_versions(artifact_id)
            versions = versions_result.get("versions", [])
        except api_client.AgentifyAPIError as exc:
            show_error("Failed to load version history.", str(exc))
            versions = []

        if not versions:
            st.info("No version history available.")
        else:
            st.write(f"{len(versions)} version(s) recorded.")

            # Version selector for comparison
            version_options = [(v["version"], f"v{v['version']} — {v.get('status', '—')}") for v in versions]
            selected_versions = st.multiselect(
                "Select up to two versions to compare",
                options=[opt[0] for opt in version_options],
                format_func=lambda v: next(label for val, label in version_options if val == v),
                max_selections=2,
                key=f"version_select_{artifact_id}",
            )

            if len(selected_versions) == 2:
                v1, v2 = sorted(selected_versions)
                st.divider()
                st.subheader(f"Comparison: v{v1} vs v{v2}")

                # Fetch both version details
                v1_data = next((v for v in versions if v["version"] == v1), None)
                v2_data = next((v for v in versions if v["version"] == v2), None)

                if v1_data and v2_data:
                    col_a, col_b = st.columns(2)
                    with col_a:
                        st.markdown(f"**Version {v1}** ({v1_data.get('status', '—')})")
                        st.caption(str(v1_data.get("created_at", ""))[:16])
                        render_artifact_content(v1_data.get("data"))
                    with col_b:
                        st.markdown(f"**Version {v2}** ({v2_data.get('status', '—')})")
                        st.caption(str(v2_data.get("created_at", ""))[:16])
                        render_artifact_content(v2_data.get("data"))

                    st.divider()
                    diff_text = version_diff(v1_data.get("data", {}), v2_data.get("data", {}))
                    render_diff(diff_text)

            # Full history table
            st.divider()
            st.subheader("All Versions")
            for v in versions:
                with st.container():
                    v_cols = st.columns([0.8, 1.4, 1.2, 3.0, 1.6])
                    v_cols[0].markdown(f"v{v.get('version')}")
                    with v_cols[1]:
                        status_badge(v.get("status"))
                    v_cols[2].caption(str(v.get("created_at", ""))[:16])
                    v_cols[3].write(v.get("change_description") or "—")
                    v_cols[4].caption(v.get("reviewer_info") or "—")
                    st.divider()

    # ---- Downstream Impact tab ----
    with tab_downstream:
        st.subheader("Downstream Impact")
        st.write(
            "When an upstream item is edited or approved, downstream items "
            "that reference it (via `source_id`) are marked stale and must be "
            "reviewed before proceeding."
        )

        current_status = artifact.get("status", "")
        if current_status == "stale":
            st.warning("This item is currently **stale** — an upstream dependency changed.")
        elif current_status == "blocked":
            st.error("This item is **blocked** — review or input is required before it can proceed.")

        # Find downstream items (children where source_id == this item)
        all_artifacts = _load_artifacts()
        downstream = [a for a in all_artifacts if a.get("source_id") == artifact_id]

        if downstream:
            st.write(f"**{len(downstream)} downstream item(s)** depend on this one:")
            for child in downstream:
                with st.container():
                    c_cols = st.columns([1.2, 1.4, 2.0, 1.2, 1.2])
                    c_cols[0].code(child["id"][:8], language="text")
                    c_cols[1].markdown(_pretty_type(child.get("type", "—")))
                    status_badge(child.get("status"))
                    c_cols[3].markdown(f"v{child.get('version', '—')}")
                    c_cols[4].markdown(child.get("status", "—").replace("_", " ").title())
                    view_key = f"view_downstream_{child['id']}"
                    if st.button("View", key=view_key, use_container_width=True):
                        st.session_state.selected_artifact_id = child["id"]
                        st.session_state.view_mode = "detail"
                        st.rerun()
                    st.divider()
        else:
            st.info("No downstream items depend on this one.")

    # ---- Copilot tab ----
    with tab_copilot:
        st.subheader("Agentify Copilot")
        st.write(
            "Ask questions about this item and get a plain-English explanation, "
            "or request a controlled edit. Suggested changes are shown as a "
            "diff before anything is saved."
        )

        # Explanation section
        if st.button("Explain This Artifact", key="copilot_explain"):
            try:
                res = api_client.explain_artifact(artifact_id)
                st.markdown(res["explanation"])
            except Exception as e:
                show_error("Failed to explain artifact", str(e))

        st.divider()

        # Edit suggestion section
        st.write("Propose a change:")
        instruction = st.text_input(
            "What would you like to change?",
            placeholder="e.g., Add a negative scenario for identical airports",
            key="copilot_edit_instr",
        )
        if st.button("Propose Change", key="copilot_propose"):
            if instruction:
                try:
                    res = api_client.propose_edit(artifact_id, instruction)
                    st.subheader("Proposed Change")
                    st.write(f"Request: {res['instruction']}")
                    st.markdown("**What changes:**")
                    render_diff(res["diff"])
                    # Store for potential save (scoped per artifact)
                    st.session_state[f"copilot_proposal_{artifact_id}"] = res
                except Exception as e:
                    show_error("Failed to propose edit", str(e))

        proposal_key = f"copilot_proposal_{artifact_id}"
        if proposal_key in st.session_state and st.session_state[proposal_key]:
            prop = st.session_state[proposal_key]
            st.info(
                "Nothing has been saved yet. Review the diff above, then save "
                "as a new version if it is correct."
            )
            if st.button("Save as New Version", type="primary", key="copilot_save"):
                try:
                    api_client.edit_artifact(
                        artifact_id,
                        prop["proposed_data"],
                        change_description=f"Copilot proposal: {prop['instruction']}"
                    )
                    show_success("Proposed edit saved as a new version.")
                    st.session_state[proposal_key] = None
                    st.session_state.refresh_key += 1
                    st.rerun()
                except Exception as e:
                    show_error("Failed to save proposal", str(e))



# ---------------------------------------------------------------------------
# Workflow Orchestration View
# ---------------------------------------------------------------------------

def _render_workflow() -> None:
    render_page_header(
        "End-to-End Workflow Orchestration",
        "Start, monitor, and approve multi-agent workflows (Jira → Requirement → Scenario → Test Case → Automation → Execution → Report)",
        icon="🚀",
    )

    # Initialize workflow session state
    if "workflow_state" not in st.session_state:
        st.session_state.workflow_state = None
    if "workflow_history" not in st.session_state:
        st.session_state.workflow_history = []

    # Start new workflow form
    with st.expander("🚀 Start New Workflow", expanded=st.session_state.workflow_state is None):
        col1, col2 = st.columns([2, 1])
        with col1:
            input_mode = st.radio("Input Source", ["Text", "Jira Issue Key", "JQL"], horizontal=True, key="wf_input_mode")
            if input_mode == "Text":
                wf_text = st.text_area("Requirement Text", placeholder="Describe the feature or story...", key="wf_text")
                wf_issue_key = wf_jql = None
            elif input_mode == "Jira Issue Key":
                wf_issue_key = st.text_input("Issue Key (e.g., PROJ-123)", key="wf_issue_key")
                wf_text = wf_jql = None
            else:
                wf_jql = st.text_input("JQL Query", placeholder="project = PROJ AND issuetype = Story", key="wf_jql")
                wf_text = wf_issue_key = None

        with col2:
            wf_target_url = st.text_input("Target URL", value="https://example.com", key="wf_target_url")
            wf_environment = st.selectbox("Environment", ["qa", "staging", "prod"], index=0, key="wf_env")
            wf_browser = st.selectbox("Browser", ["chrome", "firefox", "edge"], index=0, key="wf_browser")
            wf_report_format = st.selectbox("Report Format", ["json", "markdown", "html", "pdf"], index=0, key="wf_report_fmt")

        if st.button("Start Workflow", type="primary", key="start_wf"):
            try:
                from frontend import api_client
                result = api_client.start_workflow(
                    text=wf_text,
                    issue_key=wf_issue_key,
                    jql=wf_jql,
                    target_url=wf_target_url,
                    environment=wf_environment,
                    browser=wf_browser,
                    report_format=wf_report_format,
                )
                st.session_state.workflow_state = result
                st.session_state.workflow_history.append(result)
                show_success("Workflow started")
                st.rerun()
            except Exception as exc:
                show_error(f"Failed to start workflow: {exc}")

    # Display current workflow
    if st.session_state.workflow_state:
        state = st.session_state.workflow_state
        st.divider()

        # Status header
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Workflow ID", state.get("workflow_id", "—")[:8])
        with col2:
            status = state.get("current_stage", "unknown")
            status_badge(status)
        with col3:
            if state.get("paused"):
                st.warning("⏸ Paused – awaiting approval")
            elif state.get("current_stage") == "completed":
                show_success("✅ Completed")
            elif state.get("current_stage") == "failed":
                show_error("❌ Failed")
            else:
                st.info("🔄 Running")

        # Progress bar
        stages = ["jira", "requirement", "scenario", "test_case", "automation", "execution", "reporting", "completed"]
        current = state.get("current_stage", "jira")
        try:
            progress = (stages.index(current) + 1) / len(stages)
        except ValueError:
            progress = 0
        st.progress(progress, text=" → ".join(stages))

        # Stage artifacts
        with st.expander("📦 Stage Artifacts", expanded=True):
            artifacts = state.get("artifacts", {})
            for stage, artifact in artifacts.items():
                if artifact and isinstance(artifact, dict):
                    a_status = artifact.get("status", "—")
                    a_agent = artifact.get("agent", "—")
                    st.write(f"**{stage}**: {a_status} (agent: {a_agent})")
                    if artifact.get("output"):
                        with st.popover("View output"):
                            st.json(artifact["output"])

        # Approval actions if paused
        if state.get("paused"):
            st.divider()
            st.warning(state.get("pause_reason", "Awaiting human approval"))
            col1, col2 = st.columns(2)
            with col1:
                if st.button("✅ Approve & Continue", type="primary", key="wf_approve"):
                    try:
                        from frontend import api_client
                        result = api_client.advance_workflow(state["workflow_id"], approved=True)
                        st.session_state.workflow_state = result
                        st.session_state.workflow_history.append(result)
                        show_success("Workflow advanced")
                        st.rerun()
                    except Exception as exc:
                        show_error(f"Failed to advance: {exc}")
            with col2:
                if st.button("❌ Reject & Stop", key="wf_reject"):
                    try:
                        from frontend import api_client
                        result = api_client.advance_workflow(state["workflow_id"], approved=False)
                        st.session_state.workflow_state = result
                        st.session_state.workflow_history.append(result)
                        show_error("Workflow stopped")
                        st.rerun()
                    except Exception as exc:
                        show_error(f"Failed to stop: {exc}")

        # Cancel button
        if state.get("current_stage") not in ("completed", "failed"):
            if st.button("🛑 Cancel Workflow", key="wf_cancel"):
                try:
                    from frontend import api_client
                    result = api_client.cancel_workflow(state["workflow_id"])
                    st.session_state.workflow_state = result
                    st.session_state.workflow_history.append(result)
                    show_error("Workflow cancelled")
                    st.rerun()
                except Exception as exc:
                    show_error(f"Failed to cancel: {exc}")

        # History
        if st.session_state.workflow_history:
            with st.expander("📜 Workflow History"):
                for i, hist in enumerate(reversed(st.session_state.workflow_history)):
                    st.write(f"**Run {len(st.session_state.workflow_history) - i}** — {hist.get('current_stage', 'unknown')} — {hist.get('workflow_id', '')[:8]}")
                    if hist.get("errors"):
                        st.error("; ".join(hist["errors"]))


# ---------------------------------------------------------------------------
# Executions / Rerun View
# ---------------------------------------------------------------------------

def _render_executions() -> None:
    """Render the execution history and independent rerun workspace."""
    render_page_header(
        "Executions & Independent Reruns",
        "Monitor execution history, inspect evidence, and rerun saved test cases/scripts. "
        "Each rerun creates a new immutable run record.",
        icon="▶️",
    )

    if st.session_state.get("exec_detail_id"):
        _render_execution_detail(st.session_state.exec_detail_id)
        return

    if st.button("← Back to Artifact Review Hub", key="back_from_executions"):
        st.session_state.selected_artifact_id = None
        st.session_state.view_mode = "list"
        st.rerun()

    st.divider()

    try:
        result = api_client.list_executions()
        executions = result.get("executions", []) if isinstance(result, dict) else (result or [])
    except api_client.AgentifyAPIError as exc:
        show_error("Failed to load executions from backend.", str(exc))
        executions = []
    except Exception as exc:
        show_error("Cannot connect to backend.", str(exc))
        executions = []

    if not executions:
        st.info("No execution records found yet. Run a test case or workflow to generate records.")
        return

    col_f1, col_f2, col_f3 = st.columns([2, 2, 2])
    with col_f1:
        status_filter = st.multiselect(
            "Status",
            options=["passed", "failed", "blocked", "skipped"],
            default=[],
            key="exec_status_filter",
        )
    with col_f2:
        type_filter = st.multiselect(
            "Execution type",
            options=sorted({e.get("execution_type", "standard") for e in executions}),
            default=[],
            key="exec_type_filter",
        )
    with col_f3:
        search_id = st.text_input("Search readable ID / test case / project", key="exec_search_id")

    filtered = executions
    if status_filter:
        filtered = [e for e in filtered if e.get("status") in status_filter]
    if type_filter:
        filtered = [e for e in filtered if e.get("execution_type", "standard") in type_filter]
    if search_id:
        q = search_id.lower()
        filtered = [
            e for e in filtered
            if q in str(e.get("readable_id", "")).lower()
            or q in str(e.get("id", "")).lower()
            or q in str(e.get("artifact_id", "")).lower()
            or q in str(e.get("project_key", "")).lower()
        ]

    st.caption(f"Showing {len(filtered)} of {len(executions)} executions")

    for exec_rec in filtered:
        rid = exec_rec.get("readable_id") or exec_rec.get("id", "—")
        with st.container():
            cols = st.columns([1.8, 1.2, 1.0, 1.2, 1.6, 1.2, 1.2])
            cols[0].markdown(f"**{rid}**")
            cols[1].code(str(exec_rec.get("artifact_id", "—"))[:8], language="text")
            with cols[2]:
                status_badge(exec_rec.get("status", "—"))
            cols[3].caption(f"{exec_rec.get('duration_seconds', '—')}s")
            cols[4].caption(str(exec_rec.get("created_at", ""))[:19])
            if cols[5].button("Details", key=f"details_{exec_rec['id']}", use_container_width=True):
                st.session_state.exec_detail_id = exec_rec["id"]
                st.rerun()
            if cols[6].button("Rerun", key=f"rerun_{exec_rec['id']}", use_container_width=True):
                st.session_state.pending_rerun_id = exec_rec["id"]
                st.rerun()
            st.divider()

    if st.session_state.get("pending_rerun_id"):
        st.divider()
        st.subheader("Confirm Rerun")
        pending = next((e for e in executions if e.get("id") == st.session_state.pending_rerun_id), {})
        pending_rid = pending.get("readable_id") or st.session_state.pending_rerun_id
        st.warning(f"You are about to rerun **{pending_rid}**. This creates a new immutable run record.")

        c1, c2, c3 = st.columns([1, 1, 2])
        with c1:
            env = st.selectbox("Environment", ["qa", "staging", "prod"], index=0, key="rerun_env")
        with c2:
            browser = st.selectbox("Browser", ["chrome", "firefox", "edge"], index=0, key="rerun_browser")
        with c3:
            pass

        c_yes, c_no = st.columns(2)
        with c_yes:
            if st.button("✅ Confirm Rerun", type="primary", key="confirm_rerun_exec"):
                try:
                    res = api_client.rerun_execution(
                        st.session_state.pending_rerun_id,
                        environment=env,
                        browser=browser,
                    )
                    new_id = res.get("result", {}).get("execution_id") or res.get("result", {}).get("readable_id")
                    msg = "Rerun completed"
                    if new_id:
                        msg += f": {new_id}"
                    show_success(msg)
                    st.session_state.pending_rerun_id = None
                    st.session_state.refresh_key += 1
                    st.rerun()
                except api_client.AgentifyAPIError as exc:
                    show_error("Rerun failed.", str(exc))
                    st.session_state.pending_rerun_id = None
        with c_no:
            if st.button("❌ Cancel", key="cancel_rerun_exec"):
                st.session_state.pending_rerun_id = None
                st.rerun()


def _render_execution_detail(exec_id: str) -> None:
    """Render a single execution detail view with evidence and lineage."""
    try:
        result = api_client.list_executions()
        executions = result.get("executions", []) if isinstance(result, dict) else (result or [])
    except Exception as exc:
        show_error("Cannot load execution details.", str(exc))
        executions = []

    exec_rec = next((e for e in executions if e.get("id") == exec_id), None)
    if not exec_rec:
        show_error("Execution not found.")
        if st.button("← Back to list", key="back_detail_missing"):
            st.session_state.exec_detail_id = None
            st.rerun()
        return

    rid = exec_rec.get("readable_id") or exec_rec.get("id")
    render_page_header(f"Execution {rid}", "Execution details, evidence, and rerun lineage.", icon="▶️")

    if st.button("← Back to execution list", key="back_detail"):
        st.session_state.exec_detail_id = None
        st.rerun()

    st.divider()

    with st.container():
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Status", str(exec_rec.get("status", "—")).title())
        c2.metric("Duration", f"{exec_rec.get('duration_seconds', '—')}s")
        c3.metric("Artifact", str(exec_rec.get("artifact_id", "—"))[:8])
        c4.metric("Created", str(exec_rec.get("created_at", ""))[:19])

    st.write("**Readable ID:**", rid)
    st.write("**UUID:**", exec_rec.get("id"))
    if exec_rec.get("parent_execution_id"):
        parent = next((e for e in executions if e.get("id") == exec_rec.get("parent_execution_id")), None)
        parent_rid = parent.get("readable_id") if parent else exec_rec.get("parent_execution_id")
        st.write("**Parent execution:**", parent_rid)
    else:
        st.write("**Parent execution:**", "— (original run)")

    if exec_rec.get("project_key"):
        st.write("**Project key:**", exec_rec.get("project_key"))

    st.divider()
    st.subheader("Evidence")
    if exec_rec.get("logs"):
        with st.expander("Logs", expanded=True):
            st.code(exec_rec.get("logs"), language="text")
    else:
        st.info("Logs are not available for this execution.")

    if exec_rec.get("evidence_path"):
        st.write("**Evidence path:**", exec_rec.get("evidence_path"))
    else:
        st.info("No evidence file path recorded.")

    if exec_rec.get("script_path"):
        st.write("**Script path:**", exec_rec.get("script_path"))
    if exec_rec.get("checksum"):
        st.write("**Checksum:**", exec_rec.get("checksum"))

    if exec_rec.get("script_content"):
        with st.expander("Script content"):
            st.code(exec_rec.get("script_content"), language="python")
    else:
        st.info("Script content is not stored on this execution record.")

    st.divider()
    st.subheader("Rerun lineage")
    children = [e for e in executions if e.get("parent_execution_id") == exec_id]
    if children:
        for child in children:
            child_rid = child.get("readable_id") or child.get("id")
            st.write(f"- {child_rid} ({child.get('status')}) · {str(child.get('created_at', ''))[:19]}")
    else:
        st.caption("No reruns have been created from this execution.")

    st.divider()
    if st.button("Rerun this execution", type="primary", key="detail_rerun"):
        st.session_state.pending_rerun_id = exec_id
        st.session_state.exec_detail_id = None
        st.rerun()


# ---------------------------------------------------------------------------
# Dashboard view
# ---------------------------------------------------------------------------

def _render_dashboard() -> None:
    render_page_header("Agentify Dashboard", "Project overview, artifact status, and recent activity.", icon="📊")
    artifacts = _load_artifacts()
    try:
        result = api_client.list_executions()
        executions = result.get("executions", []) if isinstance(result, dict) else (result or [])
    except Exception:
        executions = []

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Artifacts", len(artifacts))
    m2.metric("Approved", sum(1 for a in artifacts if a.get("status") == "approved"))
    m3.metric("Needs review", sum(1 for a in artifacts if a.get("status") in ("needs_human_review", "validating")))
    m4.metric("Executions", len(executions))

    st.divider()
    st.subheader("Recent artifacts")
    for a in sorted(artifacts, key=lambda x: str(x.get("updated_at", "")), reverse=True)[:10]:
        rid = a.get("readable_id") or a.get("id", "—")
        st.write(f"- **{rid}** · {_pretty_type(a.get('type','—'))} · {a.get('status')} · v{a.get('version')}")

    st.divider()
    st.subheader("Recent executions")
    for e in executions[:10]:
        rid = e.get("readable_id") or e.get("id", "—")
        st.write(f"- **{rid}** · {e.get('status')} · {str(e.get('created_at',''))[:19]}")


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

def main() -> None:
    if st.session_state.view_mode == "detail" and st.session_state.selected_artifact_id:
        _render_artifact_detail(st.session_state.selected_artifact_id)
    elif st.session_state.view_mode == "dashboard":
        _render_dashboard()
    elif st.session_state.view_mode == "workflow":
        _render_workflow()
    elif st.session_state.view_mode == "executions":
        _render_executions()
    else:
        _render_artifact_list()


if __name__ == "__main__":
    main()
