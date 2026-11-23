
from unittest.mock import Mock, patch

import httpx
from groq import RateLimitError

from app.agents.nodes import invoke_with_retry


def create_rate_limit_error() -> RateLimitError:
    """Create a simulated Groq 429 rate-limit error."""

    request = httpx.Request(
        "POST",
        "https://api.groq.com/openai/v1/chat/completions",
    )

    response = httpx.Response(
        429,
        request=request,
        headers={"retry-after": "0"},
    )

    return RateLimitError(
        "Rate limit exceeded. Try again in 0s.",
        response=response,
        body={"error": {"code": "rate_limit_exceeded"}},
    )


def test_retry_succeeds_on_second_attempt():
    llm = Mock()
    expected_response = Mock()

    llm.invoke.side_effect = [
        create_rate_limit_error(),
        expected_response,
    ]

    with patch("app.agents.nodes.time.sleep") as sleep_mock:
        result = invoke_with_retry(
            llm,
            ["test message"],
            operation="test operation",
        )

    assert result is expected_response
    assert llm.invoke.call_count == 2
    sleep_mock.assert_called_once()

    print("TEST 1: Retry succeeds on second attempt - PASS")


def test_retry_succeeds_on_third_attempt():
    llm = Mock()
    expected_response = Mock()

    llm.invoke.side_effect = [
        create_rate_limit_error(),
        create_rate_limit_error(),
        expected_response,
    ]

    with patch("app.agents.nodes.time.sleep") as sleep_mock:
        result = invoke_with_retry(
            llm,
            ["test message"],
            operation="test operation",
        )

    assert result is expected_response
    assert llm.invoke.call_count == 3
    assert sleep_mock.call_count == 2

    print("TEST 2: Retry succeeds on third attempt - PASS")


def test_retry_fails_after_max_attempts():
    llm = Mock()

    llm.invoke.side_effect = [
        create_rate_limit_error(),
        create_rate_limit_error(),
        create_rate_limit_error(),
    ]

    with patch("app.agents.nodes.time.sleep") as sleep_mock:
        try:
            invoke_with_retry(
                llm,
                ["test message"],
                operation="test operation",
            )
        except RateLimitError:
            pass
        else:
            raise AssertionError(
                "Expected RateLimitError after maximum attempts."
            )

    assert llm.invoke.call_count == 3
    assert sleep_mock.call_count == 2

    print("TEST 3: Error propagated after maximum attempts - PASS")


def test_non_rate_limit_error_is_not_retried():
    llm = Mock()
    llm.invoke.side_effect = ValueError("Unexpected test error")

    with patch("app.agents.nodes.time.sleep") as sleep_mock:
        try:
            invoke_with_retry(
                llm,
                ["test message"],
                operation="test operation",
            )
        except ValueError:
            pass
        else:
            raise AssertionError(
                "Expected ValueError to propagate."
            )

    assert llm.invoke.call_count == 1
    sleep_mock.assert_not_called()

    print("TEST 4: Non-rate-limit error is not retried - PASS")


if __name__ == "__main__":
    test_retry_succeeds_on_second_attempt()
    test_retry_succeeds_on_third_attempt()
    test_retry_fails_after_max_attempts()
    test_non_rate_limit_error_is_not_retried()

    print("\nALL LLM RETRY TESTS: PASS")
