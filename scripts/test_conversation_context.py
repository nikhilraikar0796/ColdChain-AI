
from langchain_core.messages import (
    HumanMessage,
    AIMessage,
    ToolMessage,
)

from app.agents.nodes import (
    _get_conversation_context,
    _get_final_response_context,
)

def main():
    print("========== CONVERSATION CONTEXT TESTS ==========")

    historical_messages = [
        HumanMessage(content="Find my latest shipment."),
        AIMessage(content="I found three shipments."),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "get_telemetry_overview",
                    "args": {},
                    "id": "old-call-1",
                    "type": "tool_call",
                }
            ],
        ),
        ToolMessage(
            content='[{"record_id": 101}]',
            tool_call_id="old-call-1",
            name="get_telemetry_overview",
        ),
    ]

    current_messages = [
        HumanMessage(content="Explain the latest result."),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "get_telemetry_overview",
                    "args": {},
                    "id": "new-call-1",
                    "type": "tool_call",
                }
            ],
        ),
        ToolMessage(
            content='[{"record_id": 202}]',
            tool_call_id="new-call-1",
            name="get_telemetry_overview",
        ),
    ]

    messages = historical_messages + current_messages

    state = {
        "messages": messages,
        "turn_start_index": len(historical_messages),
    }

    context = _get_conversation_context(state)

    # TEST 1: Historical user message retained.
    assert any(
        isinstance(m, HumanMessage)
        and m.content == "Find my latest shipment."
        for m in context
    )
    print("TEST 1 - Historical human message retained: PASS")

    # TEST 2: Historical final AI answer retained.
    assert any(
        isinstance(m, AIMessage)
        and m.content == "I found three shipments."
        for m in context
    )
    print("TEST 2 - Historical final AI answer retained: PASS")

    # TEST 3: Historical AI tool call excluded.
    assert not any(
        isinstance(m, AIMessage)
        and getattr(m, "tool_calls", [])
        and m.tool_calls[0]["id"] == "old-call-1"
        for m in context
    )
    print("TEST 3 - Historical AI tool call excluded: PASS")

    # TEST 4: Historical tool response excluded.
    assert not any(
        isinstance(m, ToolMessage)
        and m.tool_call_id == "old-call-1"
        for m in context
    )
    print("TEST 4 - Historical tool response excluded: PASS")

    # TEST 5: Current-turn human message retained.
    assert any(
        isinstance(m, HumanMessage)
        and m.content == "Explain the latest result."
        for m in context
    )
    print("TEST 5 - Current human message retained: PASS")

    # TEST 6: Current-turn tool call retained.
    assert any(
        isinstance(m, AIMessage)
        and getattr(m, "tool_calls", [])
        and m.tool_calls[0]["id"] == "new-call-1"
        for m in context
    )
    print("TEST 6 - Current AI tool call retained: PASS")

    # TEST 7: Current-turn tool response retained.
    assert any(
        isinstance(m, ToolMessage)
        and m.tool_call_id == "new-call-1"
        for m in context
    )
    print("TEST 7 - Current tool response retained: PASS")


    # FINAL RESPONSE CONTEXT TESTS
    final_context = _get_final_response_context(state)

    # TEST 8: Historical conversation is retained.
    assert any(
        isinstance(m, HumanMessage)
        and m.content == "Find my latest shipment."
        for m in final_context
    )
    assert any(
        isinstance(m, AIMessage)
        and m.content == "I found three shipments."
        for m in final_context
    )
    print("TEST 8 - Historical conversation retained: PASS")

    # TEST 9: Current user question is retained.
    assert any(
        isinstance(m, HumanMessage)
        and m.content == "Explain the latest result."
        for m in final_context
    )
    print("TEST 9 - Current user question retained: PASS")

    # TEST 10: Current-turn AI tool call is excluded.
    assert not any(
        isinstance(m, AIMessage)
        and getattr(m, "tool_calls", [])
        for m in final_context
    )
    print("TEST 10 - Current AI tool call excluded: PASS")

    # TEST 11: Current-turn tool response is excluded.
    assert not any(
        isinstance(m, ToolMessage)
        for m in final_context
    )
    print("TEST 11 - Current tool response excluded: PASS")


    print("\nALL CONVERSATION CONTEXT TESTS: PASS")


if __name__ == "__main__":
    main()
