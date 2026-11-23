
from uuid import uuid4

from langchain_core.messages import HumanMessage

from app.agents.graph import agent_graph


def get_messages(thread_id: str):
    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    snapshot = agent_graph.get_state(config)

    return snapshot.values.get("messages", [])


def save_message(thread_id: str, message: HumanMessage):
    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    agent_graph.update_state(
        config,
        {"messages": [message]},
    )


def main():
    print("========== CONVERSATION MEMORY TEST ==========")

    # Generate two independent session IDs.
    session_a = f"memory-test-a-{uuid4().hex}"
    session_b = f"memory-test-b-{uuid4().hex}"

    # -----------------------------------------
    # TEST 1: First message in Session A
    # -----------------------------------------
    save_message(
        session_a,
        HumanMessage(
            content="My shipment reference is SHIPMENT-A",
            id="session-a-message-1",
        ),
    )

    messages_a = get_messages(session_a)

    assert len(messages_a) == 1
    assert "SHIPMENT-A" in messages_a[0].content

    print("TEST 1 - Session A stores its first message: PASS")

    # -----------------------------------------
    # TEST 2: Second message in Session A
    # -----------------------------------------
    save_message(
        session_a,
        HumanMessage(
            content="What was my shipment reference?",
            id="session-a-message-2",
        ),
    )

    messages_a = get_messages(session_a)

    assert len(messages_a) == 2
    assert "SHIPMENT-A" in messages_a[0].content
    assert "What was my shipment reference?" in messages_a[1].content

    print("TEST 2 - Session A retains previous messages: PASS")

    # -----------------------------------------
    # TEST 3: Independent Session B
    # -----------------------------------------
    save_message(
        session_b,
        HumanMessage(
            content="My shipment reference is SHIPMENT-B",
            id="session-b-message-1",
        ),
    )

    messages_b = get_messages(session_b)

    assert len(messages_b) == 1
    assert "SHIPMENT-B" in messages_b[0].content
    assert "SHIPMENT-A" not in messages_b[0].content

    print("TEST 3 - Session B remains independent: PASS")

    # -----------------------------------------
    # TEST 4: Session A remains unchanged
    # -----------------------------------------
    messages_a = get_messages(session_a)

    assert len(messages_a) == 2
    assert "SHIPMENT-A" in messages_a[0].content
    assert "SHIPMENT-B" not in str(messages_a)

    print("TEST 4 - Session A is isolated from Session B: PASS")

    # -----------------------------------------
    # TEST 5: Messages are not duplicated
    # -----------------------------------------
    message_ids = [
        message.id
        for message in messages_a
    ]

    assert len(message_ids) == len(set(message_ids))

    print("TEST 5 - No duplicate messages: PASS")

    print("\nALL CONVERSATION MEMORY TESTS: PASS")


if __name__ == "__main__":
    main()
