
from unittest.mock import patch

from langchain_core.messages import AIMessage, SystemMessage

from app.agents.graph import invoke_agent_graph


class FakeAgent:
    """Simulate an agent that retrieves SOP evidence only after recovery."""

    def __init__(self):
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)

        recovery_requested = any(
            isinstance(message, SystemMessage)
            and "EVIDENCE RECOVERY ATTEMPT" in message.content.upper()
            for message in messages
        )

        if len(self.calls) == 1:
            print("\nMOCK AGENT: Initial attempt - no tool call.")
            return AIMessage(
                content="I will assess the available evidence."
            )

        if len(self.calls) == 2:
            assert recovery_requested, (
                "Expected the actual evidence recovery instruction "
                "on the second agent call."
            )

            print(
                "\nMOCK AGENT: Recovery instruction detected. "
                "Calling SOP retrieval tool."
            )

            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_cold_chain_sop",
                        "args": {
                            "query": (
                                "cold-chain temperature control "
                                "requirements and handling procedures"
                            ),
                            "limit": 2,
                        },
                        "id": "recovery-sop-call-1",
                        "type": "tool_call",
                    }
                ],
            )

        if len(self.calls) == 3:
            print("\nMOCK AGENT: SOP retrieval completed.")
            return AIMessage(
                content="The requested SOP evidence has been retrieved."
            )

        raise AssertionError(
            f"Unexpected agent invocation number: {len(self.calls)}"
        )



class FakeFinalLLM:
    """Return a deterministic final response without calling Groq."""

    def invoke(self, messages):
        print("\nMOCK FINAL LLM: Generating final response.")

        return AIMessage(
            content=(
                "The assessment is complete. Official cold-chain "
                "SOP evidence was retrieved successfully after "
                "the evidence recovery step."
            )
        )


def main():
    print("=" * 70)
    print("FULL EVIDENCE RECOVERY CYCLE TEST")
    print("=" * 70)

    fake_agent = FakeAgent()
    fake_final_llm = FakeFinalLLM()

    initial_question = (
        "Retrieve and assess official cold-chain temperature "
        "control SOP guidance."
    )

    with (
        patch(
            "app.agents.nodes.get_agent",
            return_value=fake_agent,
        ),
        patch(
            "app.agents.nodes.get_llm",
            return_value=fake_final_llm,
        ),
    ):
        result = invoke_agent_graph(
            state={
                "question": initial_question,
                "intent": "SOP evidence retrieval",
                "messages": [],
                "required_evidence": ["sop"],
            },
            thread_id="full-evidence-recovery-test",
        )

    print("\n" + "-" * 70)
    print("RECOVERY CYCLE ASSERTIONS")
    print("-" * 70)

    assert len(fake_agent.calls) == 3, (
        f"Expected 3 agent calls, got {len(fake_agent.calls)}"
    )

    print("TEST 1 - Initial agent execution: PASS")

    recovery_messages = [
        message
        for message in fake_agent.calls[1]
        if isinstance(message, SystemMessage)
    ]

    assert any(
        "sop" in message.content.lower()
        for message in recovery_messages
    ), "Recovery instruction did not identify missing SOP evidence."

    print("TEST 2 - Targeted recovery instruction: PASS")

    assert result["validation_attempts"] == 2, (
        "Expected two evidence-validation attempts."
    )

    print("TEST 3 - Evidence recovery cycle executed: PASS")

    assert result["evidence_validation_status"] == "complete", (
        "Evidence validation did not complete."
    )

    assert result["validated_evidence"] == ["sop"], (
        f"Unexpected validated evidence: "
        f"{result['validated_evidence']}"
    )

    print("TEST 4 - Revalidation after SOP retrieval: PASS")

    assert result["sop_results"], (
        "No structured SOP evidence was returned."
    )

    assert result["sources"], (
        "No verified source metadata was returned."
    )

    print("TEST 5 - Actual SOP retrieval and source attribution: PASS")

    assert "complete" in result["answer"].lower(), (
        "Final response was not generated."
    )

    print("TEST 6 - Final response generation: PASS")

    assert not result["errors"], (
        f"Unexpected errors remain: {result['errors']}"
    )

    print("TEST 7 - No remaining evidence validation errors: PASS")

    print("\n" + "=" * 70)
    print("FULL EVIDENCE RECOVERY CYCLE TEST: PASS")
    print("=" * 70)

    print("\nFINAL VALIDATION STATE:")
    print("  Status:", result["evidence_validation_status"])
    print("  Attempts:", result["validation_attempts"])
    print("  Validated categories:", result["validated_evidence"])
    print("  SOP sections retrieved:", len(result["sop_results"]))
    print("  Sources:", len(result["sources"]))


if __name__ == "__main__":
    main()
