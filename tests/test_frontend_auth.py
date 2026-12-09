
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from frontend import app
from frontend.services.api_client import APIError


class StopExecution(Exception):
    """Test exception used to simulate Streamlit st.stop()."""


class DummyTab:
    """Minimal context manager for Streamlit tab testing."""

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


def stop_execution():
    raise StopExecution()


def set_context_cookie(monkeypatch, cookie=None):
    cookies = {}
    if cookie is not None:
        cookies["coldchain_session"] = cookie

    monkeypatch.setattr(
        app.st,
        "context",
        SimpleNamespace(cookies=cookies),
    )


def test_missing_session_cookie_shows_login(monkeypatch):
    login_page = Mock()

    set_context_cookie(monkeypatch)

    monkeypatch.setattr(app, "render_login_page", login_page)
    monkeypatch.setattr(app.st, "stop", stop_execution)

    with pytest.raises(StopExecution):
        app.main()

    login_page.assert_called_once()


def test_login_page_links_to_authentication_broker(monkeypatch):
    captured = {}

    monkeypatch.setattr(app.st, "title", Mock())
    monkeypatch.setattr(app.st, "subheader", Mock())
    monkeypatch.setattr(app.st, "write", Mock())

    def mock_link_button(label, url, **kwargs):
        captured["label"] = label
        captured["url"] = url
        captured.update(kwargs)

    monkeypatch.setattr(
        app.st,
        "link_button",
        mock_link_button,
    )

    app.render_login_page()

    assert captured["label"] == "Log in with Keycloak"
    assert captured["url"].endswith("/auth/login")
    assert captured["type"] == "primary"


def test_broker_token_reaches_dashboard_and_chat(monkeypatch):
    session_cookie = "a" * 48
    access_token = "transient-test-access-token"

    set_context_cookie(monkeypatch, session_cookie)

    token_helper = Mock(return_value=access_token)
    dashboard = Mock()
    chat = Mock()

    monkeypatch.setattr(
        app,
        "get_broker_access_token",
        token_helper,
    )
    monkeypatch.setattr(
        app.st,
        "tabs",
        lambda labels: (DummyTab(), DummyTab()),
    )
    monkeypatch.setattr(app.st, "write", Mock())
    monkeypatch.setattr(app.st, "markdown", Mock())

    monkeypatch.setattr(app, "load_custom_css", Mock())
    monkeypatch.setattr(app, "render_sidebar", Mock())
    monkeypatch.setattr(app, "render_header", Mock())
    monkeypatch.setattr(
        app,
        "render_operations_dashboard",
        dashboard,
    )
    monkeypatch.setattr(
        app,
        "render_chat_interface",
        chat,
    )

    app.main()

    token_helper.assert_called_once_with(session_cookie)
    dashboard.assert_called_once_with(access_token)
    chat.assert_called_once_with(access_token)


def test_invalid_broker_session_shows_login(monkeypatch):
    set_context_cookie(monkeypatch, "a" * 48)

    token_helper = Mock(
        side_effect=APIError("Session invalid.")
    )
    login_page = Mock()
    warning = Mock()

    monkeypatch.setattr(
        app,
        "get_broker_access_token",
        token_helper,
    )
    monkeypatch.setattr(app, "render_login_page", login_page)
    monkeypatch.setattr(app.st, "warning", warning)
    monkeypatch.setattr(app.st, "stop", stop_execution)

    with pytest.raises(StopExecution):
        app.main()

    token_helper.assert_called_once_with("a" * 48)
    warning.assert_called_once()
    login_page.assert_called_once()
