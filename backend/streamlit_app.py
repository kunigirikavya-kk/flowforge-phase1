import json
import os
import uuid

import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd
import requests
import streamlit as st

from app.api_client import AuthenticatedAPIClient, SessionExpiredError

API = os.getenv("FLOWFORGE_API_URL", "http://localhost:8000/api/v1")

st.set_page_config(page_title="FlowForge Python Engine", layout="wide", page_icon="F")

def api_client() -> AuthenticatedAPIClient:
    if "api_http_session" not in st.session_state:
        st.session_state.api_http_session = requests.Session()

    def save_tokens(access_token: str | None, refresh_token: str | None) -> None:
        st.session_state.access_token = access_token
        st.session_state.refresh_token = refresh_token

    return AuthenticatedAPIClient(
        API,
        access_token=st.session_state.get("access_token"),
        refresh_token=st.session_state.get("refresh_token"),
        session=st.session_state.api_http_session,
        on_tokens_changed=save_tokens,
    )


def api(method: str, path: str, token: str | None = None, **kwargs):
    client = api_client()
    if token and not client.access_token:
        client.access_token = token
    try:
        return client.request(method, path, **kwargs)
    except SessionExpiredError:
        principal = st.session_state.get("user") or {}
        if principal.get("id") is not None:
            st.session_state.expired_principal = (
                principal.get("id"),
                principal.get("organization_id"),
            )
        st.session_state.session_expired = True
        st.session_state.session_message = (
            "Your session expired. Sign in again to continue. "
            "Your unsaved workflow draft will be restored only for the same account and organization."
        )
        st.rerun()

NODE_GROUPS = {
    "Triggers": ["manual_trigger"],
    "Actions": ["create_task", "send_notification", "transform_data", "delay"],
    "Conditions": ["if_else", "business_rule"],
    "Document Processing": ["pdf_extraction"],
    "ETL": ["csv_processing", "excel_processing"],
    "Approvals": ["manager_approval"],
    "Terminal": ["success", "failure", "end"],
}

NODE_LABELS = {
    "manual_trigger": "Manual Trigger",
    "create_task": "Create Task",
    "send_notification": "Send Notification",
    "transform_data": "Transform Data",
    "delay": "Delay",
    "if_else": "If / Else",
    "business_rule": "Business Rule",
    "pdf_extraction": "PDF Extraction",
    "csv_processing": "CSV Processing",
    "excel_processing": "Excel Processing",
    "manager_approval": "Manager Approval",
    "success": "Success",
    "failure": "Failure",
    "end": "End Workflow",
}

def default_node_config(node_type: str) -> dict:
    configs = {
        "manual_trigger": {},
        "create_task": {"title": "Complete automation task"},
        "send_notification": {"title": "FlowForge notification"},
        "transform_data": {"mapping": {}},
        "delay": {"seconds": 1},
        "if_else": {"rule": {"operator": "is_true", "left": True}},
        "business_rule": {"rule": {"operator": "greater_than", "left": "${invoice.amount}", "right": 1000}},
        "pdf_extraction": {"path": ""},
        "csv_processing": {"path": "", "required_columns": [], "output": ""},
        "excel_processing": {"path": "", "sheet_name": 0, "required_columns": []},
        "manager_approval": {},
        "success": {},
        "failure": {},
        "end": {},
    }
    return configs.get(node_type, {})

def graph_preview(graph: dict):
    preview = nx.DiGraph()
    labels = {}
    colors = []
    for node in graph.get("nodes", []):
        node_id = str(node["id"])
        preview.add_node(node_id)
        labels[node_id] = f"{NODE_LABELS.get(node['type'], node['type'])}\n{node_id}"
        node_type = node["type"]
        colors.append(
            "#7E57C2" if node_type.endswith("trigger")
            else "#EF5350" if node_type in ("failure", "end")
            else "#66BB6A" if node_type == "success"
            else "#42A5F5"
        )
    for edge in graph.get("edges", []):
        preview.add_edge(
            str(edge["source"]),
            str(edge["target"]),
            label=edge.get("branch", edge.get("config", {}).get("branch", "")),
        )
    fig, ax = plt.subplots(figsize=(10, 5))
    if preview.nodes:
        try:
            pos = nx.nx_agraph.graphviz_layout(preview, prog="dot")
        except Exception:
            pos = nx.spring_layout(preview, seed=42)
        nx.draw(preview, pos, ax=ax, labels=labels, with_labels=True, node_color=colors,
                node_size=2200, font_size=8, font_weight="bold", arrows=True,
                edge_color="#8A94A6", width=1.5)
        edge_labels = {
            (source, target): data["label"]
            for source, target, data in preview.edges(data=True)
            if data.get("label")
        }
        nx.draw_networkx_edge_labels(preview, pos, edge_labels=edge_labels, ax=ax, font_size=8)
    ax.axis("off")
    st.pyplot(fig, clear_figure=True)

if "access_token" not in st.session_state:
    st.session_state.access_token = None
if "user" not in st.session_state:
    st.session_state.user = None

if st.session_state.access_token is None:
    st.title("FlowForge")
    st.caption("Intelligent Python Business Automation Engine")
    if st.session_state.get("session_message"):
        st.warning(st.session_state.session_message)
    tab_login, tab_register = st.tabs(["Sign in", "Register"])
    with tab_login:
        with st.form("login"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in")
        if submitted:
            try:
                api_client().login(email, password)
                signed_in_user = api("GET", "/auth/me")
                previous_principal = st.session_state.get("expired_principal")
                new_principal = (
                    signed_in_user.get("id"),
                    signed_in_user.get("organization_id"),
                )
                if previous_principal is not None and previous_principal != new_principal:
                    for key in list(st.session_state.keys()):
                        if key.startswith("builder_"):
                            del st.session_state[key]
                st.session_state.user = signed_in_user
                st.session_state.session_expired = False
                st.session_state.session_message = ""
                st.session_state.expired_principal = None
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
    with tab_register:
        with st.form("register"):
            full_name = st.text_input("Full name")
            org_name = st.text_input("Organization name")
            reg_email = st.text_input("Email", key="reg_email")
            reg_password = st.text_input("Password", type="password", key="reg_password", help="Use 12–128 characters; a memorable passphrase works well.")
            reg_confirm = st.text_input("Confirm password", type="password", key="reg_confirm")
            registered = st.form_submit_button("Create workspace")
        if registered and not reg_confirm:
            st.error("Confirm your password.")
        elif registered and reg_confirm != reg_password:
            st.error("Passwords do not match.")
        elif registered:
            try:
                api("POST", "/auth/register", json={
                    "email": reg_email,
                    "full_name": full_name,
                    "password": reg_password,
                    "organization_name": org_name,
                })
                st.success("Workspace created. Sign in with the account.")
            except Exception as exc:
                st.error(str(exc))
    st.stop()

st.sidebar.title("FlowForge")
st.sidebar.caption("Python Automation Engine")
page = st.sidebar.radio("Navigate", [
    "Overview",
    "Workflows",
    "Graph Builder",
    "Executions",
    "Documents",
    "Invoice Automation",
    "ETL Pipelines",
    "Tasks and Approvals",
    "Analytics",
    "AI Assistant",
])
if st.sidebar.button("Sign out"):
    logout_error = api_client().logout()
    for key in list(st.session_state.keys()):
        if key.startswith("builder_"):
            del st.session_state[key]
    st.session_state.user = None
    st.session_state.session_expired = False
    st.session_state.session_message = logout_error or ""
    st.session_state.expired_principal = None
    st.rerun()

token = st.session_state.access_token

if page == "Overview":
    st.title("Overview")
    try:
        overview = api("GET", "/analytics/overview", token)
        metrics = [
            ("Workflows", overview["total_workflows"]),
            ("Executions", overview["total_executions"]),
            ("Successful", overview["successful_executions"]),
            ("Failed", overview["failed_executions"]),
            ("Assigned tasks", overview["assigned_tasks"]),
            ("Pending approvals", overview["pending_approvals"]),
        ]
        columns = st.columns(3)
        for index, (label, value) in enumerate(metrics):
            columns[index % 3].metric(label, value)
    except Exception as exc:
        st.error(f"Unable to load overview: {exc}")

elif page == "Workflows":
    st.title("Workflows")
    try:
        workflows = api("GET", "/workflows", token)
        st.dataframe(pd.DataFrame(workflows), use_container_width=True)
        with st.form("create_workflow"):
            name = st.text_input("Workflow name")
            description = st.text_area("Description")
            create = st.form_submit_button("Create")
        if create:
            api("POST", "/workflows", token, json={"name": name, "description": description})
            st.success("Workflow created")
            st.rerun()
    except Exception as exc:
        st.error(str(exc))

elif page == "Graph Builder":
    st.title("Workflow Graph Builder")
    st.caption("Design, validate, publish and execute workflows using registered Python plugins.")

    try:
        workflows = api("GET", "/workflows", token)
    except Exception as exc:
        st.error(f"Unable to load workflows: {exc}")
        st.stop()

    templates = {
        "Employee Onboarding": {
            "name": "Employee Onboarding",
            "description": "Create an onboarding task, require manager approval and complete.",
            "graph": {
                "nodes": [
                    {"id": "trigger", "type": "manual_trigger", "name": "Manual Trigger", "config": {}},
                    {
                        "id": "onboarding_task",
                        "type": "create_task",
                        "name": "Create Onboarding Task",
                        "config": {"title": "Complete employee onboarding"},
                    },
                    {"id": "hr_approval", "type": "manager_approval", "name": "Manager Approval", "config": {}},
                    {"id": "success", "type": "success", "name": "Onboarding Completed", "config": {}},
                ],
                "edges": [
                    {"id": "edge-1", "source": "trigger", "target": "onboarding_task"},
                    {"id": "edge-2", "source": "onboarding_task", "target": "hr_approval"},
                    {"id": "edge-3", "source": "hr_approval", "target": "success"},
                ],
            },
        },
        "Invoice Processing": {
            "name": "Invoice Processing",
            "description": "Extract invoice PDF data, apply an approval threshold and complete.",
            "graph": {
                "nodes": [
                    {"id": "trigger", "type": "manual_trigger", "name": "Manual Trigger", "config": {}},
                    {
                        "id": "extract_pdf",
                        "type": "pdf_extraction",
                        "name": "Extract Invoice PDF",
                        "config": {"path": ""},
                    },
                    {
                        "id": "approval_rule",
                        "type": "business_rule",
                        "name": "Invoice Approval Threshold",
                        "config": {
                            "rule": {
                                "operator": "greater_than",
                                "left": "${invoice.amount}",
                                "right": 50000,
                            }
                        },
                    },
                    {"id": "approval", "type": "manager_approval", "name": "Manager Approval", "config": {}},
                    {"id": "success", "type": "success", "name": "Invoice Processed", "config": {}},
                    {"id": "rejected", "type": "failure", "name": "Invoice Rejected", "config": {}},
                ],
                "edges": [
                    {"id": "edge-1", "source": "trigger", "target": "extract_pdf"},
                    {"id": "edge-2", "source": "extract_pdf", "target": "approval_rule"},
                    {"id": "edge-3", "source": "approval_rule", "target": "approval", "branch": "true"},
                    {"id": "edge-4", "source": "approval_rule", "target": "success", "branch": "false"},
                    {"id": "edge-5", "source": "approval", "target": "success", "branch": "approved"},
                    {"id": "edge-6", "source": "approval", "target": "rejected", "branch": "rejected"},
                ],
            },
        },
        "CSV and Excel ETL": {
            "name": "CSV and Excel ETL",
            "description": "Clean and export CSV data through the registered ETL plugins.",
            "graph": {
                "nodes": [
                    {"id": "trigger", "type": "manual_trigger", "name": "Manual Trigger", "config": {}},
                    {
                        "id": "csv_input",
                        "type": "csv_processing",
                        "name": "Process CSV",
                        "config": {"path": "", "required_columns": [], "output": ""},
                    },
                    {
                        "id": "excel_output",
                        "type": "excel_processing",
                        "name": "Process Excel",
                        "config": {"path": "", "sheet_name": 0, "required_columns": []},
                    },
                    {"id": "success", "type": "success", "name": "ETL Completed", "config": {}},
                ],
                "edges": [
                    {"id": "edge-1", "source": "trigger", "target": "csv_input"},
                    {"id": "edge-2", "source": "csv_input", "target": "excel_output"},
                    {"id": "edge-3", "source": "excel_output", "target": "success"},
                ],
            },
        },
    }

    top_left, top_right = st.columns([3, 2])
    with top_left:
        workflow_labels = {f"{item['id']} — {item['name']}": item["id"] for item in workflows}
        workflow_labels["Create a new draft"] = None
        selected_label = st.selectbox("Existing workflow", list(workflow_labels))
        selected_workflow_id = workflow_labels[selected_label]
    with top_right:
        template_name = st.selectbox("Ready-to-use template", list(templates))
        if st.button("Create template draft"):
            template = templates[template_name]
            try:
                created = api(
                    "POST",
                    "/workflows",
                    token,
                    json={
                        "name": template["name"],
                        "description": template["description"],
                        "graph_json": template["graph"],
                        "category": "Automation",
                    },
                )
                st.success(f"Created draft workflow: {created['name']}")
                st.session_state.builder_graph = template["graph"]
                st.session_state.selected_workflow_id = created["id"]
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

    if "builder_graph" not in st.session_state:
        st.session_state.builder_graph = {
            "nodes": [
                {"id": "trigger", "type": "manual_trigger", "name": "Manual Trigger", "config": {}},
                {"id": "success", "type": "success", "name": "Success", "config": {}},
            ],
            "edges": [{"id": "edge-1", "source": "trigger", "target": "success"}],
        }

    selection_key = f"builder_selection_{selected_workflow_id}"
    if selected_workflow_id is not None and st.session_state.get(selection_key) != selected_workflow_id:
        try:
            selected = api("GET", f"/workflows/{selected_workflow_id}", token)
            st.session_state.builder_graph = selected.get("graph_json") or st.session_state.builder_graph
            st.session_state[selection_key] = selected_workflow_id
        except Exception as exc:
            st.error(str(exc))
    if selected_workflow_id is None:
        st.session_state.builder_graph = st.session_state.get("builder_graph", {
            "nodes": [
                {"id": "trigger", "type": "manual_trigger", "name": "Manual Trigger", "config": {}},
                {"id": "success", "type": "success", "name": "Success", "config": {}},
            ],
            "edges": [{"id": "edge-1", "source": "trigger", "target": "success"}],
        })

    try:
        node_type_response = api("GET", "/workflow-node-types", token)
        registered_types = node_type_response["node_types"]
    except Exception:
        registered_types = [node_type for group in NODE_GROUPS.values() for node_type in group]

    graph = st.session_state.builder_graph

    left, center, right = st.columns([1, 2.2, 1.35])
    with left:
        st.subheader("Available Nodes")
        for group_name, types in NODE_GROUPS.items():
            available = [node_type for node_type in types if node_type in registered_types]
            if not available:
                continue
            with st.expander(group_name, expanded=group_name in ("Triggers", "Terminal")):
                for node_type in available:
                    st.caption(NODE_LABELS[node_type])

        st.subheader("Add Node")
        add_type = st.selectbox(
            "Node type",
            registered_types,
            format_func=lambda value: NODE_LABELS.get(value, value),
            key="builder_add_type",
        )
        add_name = st.text_input("Display name", value=NODE_LABELS.get(add_type, add_type), key="builder_add_name")
        if st.button("+ Add node", use_container_width=True):
            node_id = f"{add_type}_{uuid.uuid4().hex[:6]}"
            graph["nodes"].append({
                "id": node_id,
                "type": add_type,
                "name": add_name.strip() or NODE_LABELS.get(add_type, add_type),
                "config": default_node_config(add_type),
            })
            st.session_state.builder_graph = graph
            st.success(f"Added {node_id}")
            st.rerun()

        st.subheader("Remove Node")
        node_options = {node["id"]: node for node in graph["nodes"]}
        remove_node_id = st.selectbox("Node", list(node_options), key="builder_remove_node")
        if st.button("Remove selected node", use_container_width=True):
            graph["nodes"] = [node for node in graph["nodes"] if node["id"] != remove_node_id]
            graph["edges"] = [
                edge for edge in graph["edges"]
                if edge["source"] != remove_node_id and edge["target"] != remove_node_id
            ]
            st.session_state.builder_graph = graph
            st.rerun()

    with center:
        st.subheader("Graph Preview")
        graph_preview(graph)

        st.subheader("Connections")
        node_ids = [node["id"] for node in graph["nodes"]]
        if len(node_ids) >= 2:
            source_id = st.selectbox("Source", node_ids, key="builder_edge_source")
            target_id = st.selectbox("Target", node_ids, key="builder_edge_target")
            branch_label = st.selectbox(
                "Optional route label",
                ["None", "true", "false", "approved", "rejected"],
                key="builder_edge_branch",
            )
            if st.button("Create connection"):
                if source_id == target_id:
                    st.error("A node cannot connect to itself.")
                elif any(edge["source"] == source_id and edge["target"] == target_id for edge in graph["edges"]):
                    st.warning("This connection already exists.")
                else:
                    edge = {
                        "id": f"edge-{uuid.uuid4().hex[:6]}",
                        "source": source_id,
                        "target": target_id,
                    }
                    if branch_label != "None":
                        edge["branch"] = branch_label
                    graph["edges"].append(edge)
                    st.session_state.builder_graph = graph
                    st.rerun()
        edge_labels = {
            f"{edge['source']} -> {edge['target']}": edge["id"]
            for edge in graph["edges"]
        }
        if edge_labels:
            remove_edge_id = st.selectbox("Connection to remove", list(edge_labels), key="builder_edge_remove")
            if st.button("Remove connection"):
                graph["edges"] = [edge for edge in graph["edges"] if edge["id"] != edge_labels[remove_edge_id]]
                st.session_state.builder_graph = graph
                st.rerun()

    with right:
        st.subheader("Node Configuration")
        if graph["nodes"]:
            selected_node_id = st.selectbox(
                "Configure node",
                [node["id"] for node in graph["nodes"]],
                key="builder_config_node",
            )
            selected_node = next(node for node in graph["nodes"] if node["id"] == selected_node_id)
            node_name = st.text_input(
                "Display name",
                value=selected_node.get("name", selected_node_id),
                key=f"builder_node_name_{selected_node_id}",
            )
            config_text = st.text_area(
                "Configuration JSON",
                value=json.dumps(selected_node.get("config", {}), indent=2),
                height=220,
                key=f"builder_node_config_{selected_node_id}",
            )
            if st.button("Apply node configuration"):
                try:
                    selected_node["name"] = node_name
                    selected_node["config"] = json.loads(config_text)
                    st.session_state.builder_graph = graph
                    st.success("Node configuration applied.")
                except json.JSONDecodeError as exc:
                    st.error(f"Invalid configuration JSON: {exc}")

    st.divider()
    graph_text = st.text_area(
        "Advanced Graph JSON",
        value=json.dumps(graph, indent=2),
        height=320,
        key="builder_advanced_json",
    )
    if st.button("Apply advanced JSON"):
        try:
            applied_graph = json.loads(graph_text)
            st.session_state.builder_graph = applied_graph
            st.success("Advanced JSON applied to the visual builder.")
            st.rerun()
        except json.JSONDecodeError as exc:
            st.error(f"Invalid graph JSON: {exc}")

    uploaded_json = st.file_uploader("Import workflow JSON", type=["json"])
    if uploaded_json is not None:
        try:
            imported_graph = json.loads(uploaded_json.getvalue().decode("utf-8"))
            if st.button("Apply imported JSON"):
                st.session_state.builder_graph = imported_graph
                st.success("Workflow JSON imported.")
                st.rerun()
        except Exception as exc:
            st.error(f"Unable to import JSON: {exc}")

    st.download_button(
        "Export workflow JSON",
        data=json.dumps(graph, indent=2),
        file_name="flowforge-workflow.json",
        mime="application/json",
    )

    from app.engine.graph import WorkflowGraph
    from app.engine.validator import validate_graph

    try:
        json_graph = json.loads(graph_text)
    except json.JSONDecodeError as exc:
        json_graph = None
        st.error(f"Invalid graph JSON: {exc}")

    if json_graph is not None:
        validation_errors = validate_graph(json_graph)
        validation_errors.extend(WorkflowGraph(json_graph).validate())
        validation_errors = list(dict.fromkeys(validation_errors))
        if validation_errors:
            st.subheader("Validation Messages")
            for error in validation_errors:
                st.error(error)
        else:
            st.success("Graph validation passed.")

        action_left, action_middle, action_right = st.columns(3)
        with action_left:
            if st.button("Save Draft", use_container_width=True, disabled=selected_workflow_id is None):
                try:
                    api(
                        "PATCH",
                        f"/workflows/{selected_workflow_id}",
                        token,
                        json={"graph_json": json_graph, "status": "draft"},
                    )
                    st.session_state.builder_graph = json_graph
                    st.success("Draft saved.")
                except Exception as exc:
                    st.error(str(exc))
        with action_middle:
            if st.button("Publish Workflow", use_container_width=True, disabled=selected_workflow_id is None):
                if validation_errors:
                    st.error("Fix validation errors before publishing.")
                else:
                    try:
                        api("PATCH", f"/workflows/{selected_workflow_id}", token, json={"graph_json": json_graph})
                        result = api("POST", f"/workflows/{selected_workflow_id}/publish", token)
                        st.success(f"Published version {result['version']}.")
                    except Exception as exc:
                        st.error(str(exc))
        with action_right:
            if st.button("Execute Workflow", use_container_width=True, disabled=selected_workflow_id is None):
                if validation_errors:
                    st.error("Fix validation errors before execution.")
                else:
                    try:
                        api("PATCH", f"/workflows/{selected_workflow_id}", token, json={"graph_json": json_graph})
                        execution = api(
                            "POST",
                            f"/workflows/{selected_workflow_id}/execute",
                            token,
                        )
                        st.session_state.builder_execution_id = execution["id"]
                        st.success(f"Execution {execution['id']}: {execution['status']}")
                    except Exception as exc:
                        st.error(str(exc))

        execution_id = st.session_state.get("builder_execution_id")
        if execution_id:
            st.subheader("Execution Details")
            try:
                logs = api("GET", f"/executions/{execution_id}/logs", token)
                st.metric("Execution Status", logs["status"])
                if logs["duration_seconds"] is not None:
                    st.metric("Duration", f"{logs['duration_seconds']} seconds")
                if logs["error"]:
                    st.error(logs["error"])
                if logs["nodes"]:
                    st.dataframe(pd.DataFrame(logs["nodes"]), use_container_width=True)
                st.json(logs["context"])
            except Exception as exc:
                st.error(str(exc))

elif page == "Executions":
    st.title("Execution History")
    try:
        executions = api("GET", "/executions", token)
        st.dataframe(pd.DataFrame(executions), use_container_width=True)
    except Exception as exc:
        st.error(str(exc))

elif page == "Documents":
    st.title("Document Processing")
    uploaded = st.file_uploader("PDF, Excel, CSV or JSON", type=["pdf", "xlsx", "xls", "csv", "json"])
    if uploaded:
        if st.button("Process document"):
            try:
                result = api(
                    "POST",
                    "/python/documents/process",
                    token,
                    files={"file": (uploaded.name, uploaded.getvalue())},
                )
                st.write(result)
            except Exception as exc:
                st.error(str(exc))

elif page == "Invoice Automation":
    st.title("Invoice Automation")
    uploaded = st.file_uploader("Invoice PDF", type=["pdf"])
    if uploaded and st.button("Extract invoice"):
        try:
            result = api(
                "POST",
                "/python/invoices/extract",
                token,
                files={"file": (uploaded.name, uploaded.getvalue())},
            )
            st.json(result)
        except Exception as exc:
            st.error(str(exc))

elif page == "ETL Pipelines":
    st.title("ETL Pipelines")
    uploaded = st.file_uploader("CSV, Excel or JSON", type=["csv", "xlsx", "xls", "json"])
    if uploaded:
        try:
            name = uploaded.name.lower()
            if name.endswith(".csv"):
                frame = pd.read_csv(uploaded)
            elif name.endswith((".xlsx", ".xls")):
                frame = pd.read_excel(uploaded)
            else:
                frame = pd.read_json(uploaded)
            frame = frame.drop_duplicates().dropna(how="all")
            st.write(f"{len(frame)} rows after cleaning")
            st.dataframe(frame, use_container_width=True)
        except Exception as exc:
            st.error(str(exc))

elif page == "Tasks and Approvals":
    st.title("Tasks and Approvals")
    try:
        tasks = api("GET", "/tasks", token)
        approvals = api("GET", "/approvals", token)
        st.subheader("Tasks")
        st.dataframe(pd.DataFrame(tasks), use_container_width=True)
        st.subheader("Approvals")
        st.dataframe(pd.DataFrame(approvals), use_container_width=True)
        pending_approvals = [item for item in approvals if item.get("status") == "pending"]
        if pending_approvals:
            approval_options = {
                f"Execution {item['execution_id']} — {item['node_id']} (approval {item['id']})": item["id"]
                for item in pending_approvals
            }
            approval_label = st.selectbox("Pending approval", list(approval_options))
            comments = st.text_input("Approval comments")
            approve_col, reject_col = st.columns(2)
            with approve_col:
                if st.button("Approve and resume workflow", use_container_width=True):
                    try:
                        result = api(
                            "POST",
                            f"/approvals/{approval_options[approval_label]}/approve",
                            token,
                            json={"comments": comments or None},
                        )
                        st.success(f"Approval recorded; execution {result['execution_status']}.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
            with reject_col:
                if st.button("Reject and resume workflow", use_container_width=True):
                    try:
                        result = api(
                            "POST",
                            f"/approvals/{approval_options[approval_label]}/reject",
                            token,
                            json={"comments": comments or None},
                        )
                        st.success(f"Rejection recorded; execution {result['execution_status']}.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
    except Exception as exc:
        st.error(str(exc))

elif page == "Analytics":
    st.title("Analytics")
    try:
        overview = api("GET", "/analytics/overview", token)
        st.bar_chart(pd.DataFrame([overview]).T)
    except Exception as exc:
        st.error(str(exc))

elif page == "AI Assistant":
    st.title("AI Assistant")
    prompt = st.text_area("Describe a business process")
    if st.button("Generate"):
        try:
            result = api("POST", "/ai/generate-workflow", token, json={"prompt": prompt})
            st.info(result["detail"])
        except Exception as exc:
            st.error(str(exc))
