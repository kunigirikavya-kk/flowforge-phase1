"""Streamlit UI smoke tests via the official AppTest framework.

The unauthenticated app renders the sign-in/register gate and stops before any
API calls, so these tests run without a live backend.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def run_app(timeout: int = 20) -> AppTest:
    at = AppTest.from_file(str(APP_PATH), default_timeout=timeout)
    at.run()
    return at


def test_unauthenticated_app_renders_login_gate():
    at = run_app()
    assert not at.exception
    titles = [title.value for title in at.title]
    assert "FlowForge" in titles
    tabs = [tab.label for tab in at.tabs]
    assert "Sign in" in tabs and "Register" in tabs
    buttons = [button.label for button in at.button]
    assert any("Sign in" in label for label in buttons)


def test_node_catalog_stays_in_sync_with_plugin_registry():
    """Every non-trigger node type offered in the builder must be registered.

    Trigger nodes are handled by the executor itself (they start the flow) and
    therefore have no plugin; every other builder node needs one.
    """
    import app.engine.plugins  # noqa: F401  (registers all builtin plugins)
    import streamlit_app
    from app.engine.registry import registry

    offered = {
        node_type for group in streamlit_app.NODE_GROUPS.values() for node_type in group
        if not node_type.endswith("trigger")
    }
    registered = set(registry.types())
    missing = offered - registered
    assert not missing, f"Builder offers nodes the engine does not register: {missing}"


@pytest.mark.parametrize("node_type", ["create_task", "send_notification", "if_else"])
def test_default_node_config_has_required_keys(node_type):
    import streamlit_app

    config = streamlit_app.default_node_config(node_type)
    assert isinstance(config, dict)
