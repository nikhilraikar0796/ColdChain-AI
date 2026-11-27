
from unittest.mock import patch

from langchain_core.messages import AIMessage, SystemMessage

from app.agents import nodes


def make_state():
    return {
        "messages": [],
        "turn_start_index": 0,
        "required_evidence": ["sql", "sop"],
        "validated_evidence": ["sql"],
        "validation_attempts": 2,
        "evidence_validation_status": "incomplete",
        "errors": [
            "Required evidence was not retrieved after recovery: sop"
        ],
    }


def run_mocked_response_node(
    validation_issues,
    unsupported_sop_claim=False,
):
    with (
        patch.object(nodes, "get_llm", return_value=object()),
        patch.object(
            nodes,
            "invoke_with_retry",
            return_value=AIMessage(
                content="The assessment is incomplete."
            ),
        ),
        patch.object(
            nodes,
            "validate_final_answer",
            return_value=validation_issues,
        ),
        patch.object(
            nodes,
            "_has_unsupported_sop_claims",
            return_value=unsupported_sop_claim,
        ),
        patch.object(
            nodes,
            "build_combined_evidence_fallback",
            return_value="Conservative evidence-based fallback.",
        ) as mock_fallback,
    ):
        result = nodes.response_node(make_state())

    return result, mock_fallback


def test_validation_context():
    print("\nTEST 1: Evidence validation context")

    captured_messages = []

    def fake_invoke_with_retry(
        runnable,
        messages,
        operation,
        **kwargs,
    ):
        captured_messages.extend(messages)

        assert operation == "final answer generation"

        return AIMessage(
            content=(
                "The assessment is incomplete. "
                "SQL evidence was validated, but SOP evidence "
                "could not be retrieved after recovery."
            )
        )

    with (
        patch.object(nodes, "get_llm", return_value=object()),
        patch.object(
            nodes,
            "invoke_with_retry",
            side_effect=fake_invoke_with_retry,
        ),
    ):
        result = nodes.response_node(make_state())

    system_messages = [
        message.content
        for message in captured_messages
        if isinstance(message, SystemMessage)
    ]

    assert system_messages, "No system prompt was captured."

    prompt = "\n".join(system_messages)

    required_fragments = [
        "Required evidence categories: ['sql', 'sop']",
        "Successfully validated categories: ['sql']",
        "Missing evidence categories: ['sop']",
        "Validation status: incomplete",
        "Validation attempts: 2",
        "Required evidence was not retrieved after recovery: sop",
        "explicitly disclose this limitation",
        "not retrieved",
    ]

    for fragment in required_fragments:
        assert fragment in prompt, (
            f"Validation context missing: {fragment}"
        )

    assert result["answer"]
    print("PASS: Evidence validation context reaches final LLM.")


def test_successful_response_diagnostics():
    print("\nTEST 2: Successful response diagnostics")

    result, mock_fallback = run_mocked_response_node([])

    assert result["response_validation_status"] == "passed"
    assert result["response_used_fallback"] is False
    assert result["response_validation_issues"] == []
    assert mock_fallback.call_count == 0

    print("PASS: Status is passed.")
    print("PASS: Fallback was not used.")
    print("PASS: Validation issues are empty.")


def test_grounding_failure_diagnostics():
    print("\nTEST 3: Grounding failure diagnostics")

    issues = [
        "Unsupported operational execution claim."
    ]

    result, mock_fallback = run_mocked_response_node(issues)

    assert result["response_validation_status"] == "failed"
    assert result["response_used_fallback"] is True
    assert result["response_validation_issues"] == issues
    assert result["answer"] == (
        "Conservative evidence-based fallback."
    )
    assert mock_fallback.call_count == 1

    print("PASS: Status is failed.")
    print("PASS: Fallback was used.")
    print("PASS: Original validation issues are preserved.")


def test_unsupported_sop_diagnostics():
    print("\nTEST 4: Unsupported SOP assertion diagnostics")

    result, mock_fallback = run_mocked_response_node(
        validation_issues=[],
        unsupported_sop_claim=True,
    )

    assert result["response_validation_status"] == "failed"
    assert result["response_used_fallback"] is True

    assert any(
        "SOP policy assertion" in issue
        for issue in result["response_validation_issues"]
    ), "SOP validation issue was not preserved."

    assert mock_fallback.call_count == 1

    print("PASS: Unsupported SOP assertion causes validation failure.")
    print("PASS: SOP issue is included in diagnostics.")
    print("PASS: Fallback was used.")


def main():
    print("=" * 70)
    print("RESPONSE VALIDATION AND DIAGNOSTICS TEST SUITE")
    print("=" * 70)

    test_validation_context()
    test_successful_response_diagnostics()
    test_grounding_failure_diagnostics()
    test_unsupported_sop_diagnostics()

    print("\n" + "=" * 70)
    print("ALL RESPONSE VALIDATION DIAGNOSTICS TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()
