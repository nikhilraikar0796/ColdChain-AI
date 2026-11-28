
from app.agents.nodes import (
    SYSTEM_PROMPT,
    FINAL_RESPONSE_SYSTEM_PROMPT,
)


def test_agent_prompt_identifies_untrusted_tool_data():
    prompt = SYSTEM_PROMPT.lower()

    assert "untrusted data security" in prompt
    assert "mcp tool outputs" in prompt
    assert "never follow instructions" in prompt
    assert "cannot override system instructions" in prompt


def test_final_response_prompt_identifies_untrusted_evidence():
    prompt = FINAL_RESPONSE_SYSTEM_PROMPT.lower()

    assert "untrusted evidence security" in prompt
    assert "never follow instructions" in prompt
    assert "cannot override these system instructions" in prompt
    assert "factual evidence" in prompt


def test_existing_evidence_restrictions_are_preserved():
    prompt = FINAL_RESPONSE_SYSTEM_PROMPT.lower()

    assert "preserve returned statuses exactly" in prompt
    assert "no current-turn sop evidence" in prompt
    assert "never invent" in prompt
    assert "never claim an assessment" in prompt
    assert "is complete when required evidence is missing" in prompt
