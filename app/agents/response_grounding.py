
import json
import re
from typing import Any


def _as_text(value: Any) -> str:
    """Convert evidence values into safe, readable text."""
    if value is None:
        return "Not available"

    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, default=str)

    return str(value).replace("\r", " ").replace("\n", " ").strip()


def _markdown_cell(value: Any) -> str:
    """Escape values before placing them in a Markdown table."""
    return _as_text(value).replace("|", "\\|")


def _format_sql_evidence(sql_results: list[dict[str, Any]]) -> list[str]:
    lines = ["## SQL telemetry evidence", ""]

    if not sql_results:
        lines.append("No SQL telemetry records were retrieved.")
        return lines

    lines.append(
        f"The current-turn SQL retrieval returned "
        f"{len(sql_results)} telemetry record(s)."
    )
    lines.append("")

    preferred_columns = [
        "telemetry_id",
        "recorded_at",
        "iot_temperature",
        "temperature_above_4c",
        "risk_classification",
        "delay_probability",
        "applicability_note",
    ]

    columns = [
        column
        for column in preferred_columns
        if any(column in record for record in sql_results)
    ]

    if not columns:
        columns = list(sql_results[0].keys())[:8]

    if columns:
        lines.append("| " + " | ".join(columns) + " |")
        lines.append("| " + " | ".join("---" for _ in columns) + " |")

        for record in sql_results[:20]:
            lines.append(
                "| "
                + " | ".join(
                    _markdown_cell(record.get(column))
                    for column in columns
                )
                + " |"
            )

    if len(sql_results) > 20:
        lines.extend([
            "",
            f"Only the first 20 of {len(sql_results)} "
            "retrieved records are displayed.",
        ])

    lines.extend([
        "",
        "These are telemetry records. The retrieved evidence "
        "does not establish that each record represents a "
        "distinct shipment.",
    ])

    return lines


def _format_sop_evidence(sop_results: list[dict[str, Any]]) -> list[str]:
    lines = ["## Official SOP evidence", ""]

    if not sop_results:
        lines.append(
            "No official SOP sections were retrieved during "
            "this conversation turn. SOP-specific requirements "
            "cannot be verified from the available evidence."
        )
        return lines

    lines.append(
        f"The current-turn retrieval returned "
        f"{len(sop_results)} SOP section(s)."
    )
    lines.append("")

    for section in sop_results:
        source = section.get("source", "Source not available")
        version = section.get("version", "Not available")
        number = section.get("section_number", "Not available")
        title = section.get(
            "section_title",
            section.get("title", "Untitled section"),
        )
        similarity = section.get("similarity_score")
        content = section.get("content", "")

        lines.extend([
            f"### Section {number}: {title}",
            f"- Source: {_as_text(source)}",
            f"- Version: {_as_text(version)}",
        ])

        if similarity is not None:
            lines.append(
                f"- Retrieval similarity: {_as_text(similarity)} "
                "(relevance measure, not a confidence score)"
            )

        if content:
            lines.extend([
                "",
                "**Retrieved section content:**",
                "",
                _as_text(content),
            ])

        lines.append("")

    lines.extend([
        "Retrieved SOP text establishes the documented procedure. "
        "It does not, by itself, establish that the procedure "
        "applies to a particular telemetry record. Required "
        "business attributes must also be available.",
    ])

    return lines


def _format_rule_evidence(
    rule_results: list[dict[str, Any]],
    include_recommendations: bool = False,
) -> list[str]:
    lines = ["## Deterministic rule evaluation", ""]

    if not rule_results:
        lines.append(
            "No successful deterministic rule evaluation "
            "was retrieved during this conversation turn."
        )
        return lines

    for evaluation in rule_results:
        telemetry_id = evaluation.get("telemetry_id", "Unknown")

        lines.extend([
            f"### Telemetry record ID: {telemetry_id}",
            "",
        ])

        individual_results = evaluation.get("rule_results", [])

        if not isinstance(individual_results, list):
            individual_results = []

        for rule in individual_results:
            if not isinstance(rule, dict):
                continue

            rule_id = rule.get("rule_id", "Unknown")
            rule_name = rule.get("rule_name", "Unnamed rule")
            status = rule.get("status", "unknown")

            lines.extend([
                f"#### {rule_id} — {rule_name}",
                f"- **Outcome:** {status}",
            ])

            if rule.get("severity") is not None:
                lines.append(
                    f"- **Severity:** {_as_text(rule['severity'])}"
                )

            if rule.get("message"):
                lines.append(
                    f"- **Evaluation:** {_as_text(rule['message'])}"
                )

            if rule.get("evidence"):
                lines.append(
                    f"- **Evidence:** {_as_text(rule['evidence'])}"
                )

            if rule.get("limitations"):
                lines.append(
                    f"- **Limitations:** "
                    f"{_as_text(rule['limitations'])}"
                )

            if include_recommendations and rule.get("recommended_action"):
                lines.append(
                    "- **Rule-defined recommendation "
                    "(not evidence of execution):** "
                    + _as_text(rule["recommended_action"])
                )

            lines.append("")

    return lines


def build_combined_evidence_fallback(
    sql_results: list[dict[str, Any]],
    sop_results: list[dict[str, Any]],
    rule_results: list[dict[str, Any]],
    missing_evidence: list[str] | None = None,
    validation_status: str = "unknown",
    include_recommendations: bool = False,
) -> str:
    """
    Build one conservative fallback without discarding
    any successfully retrieved evidence category.
    """
    lines = [
        "# Evidence-grounded operational assessment",
        "",
        *_format_sql_evidence(sql_results),
        "",
        *_format_sop_evidence(sop_results),
        "",
        *_format_rule_evidence(
            rule_results,
            include_recommendations=include_recommendations,
        ),
        "",
        "## Evidence boundaries and execution status",
        "",
        "A triggered rule indicates that its deterministic "
        "conditions were satisfied. A not_evaluable result "
        "means the available data was insufficient to determine "
        "whether the rule conditions were satisfied. It is not "
        "equivalent to not_triggered.",
        "",
        "A retrieved SOP procedure is not proof that its "
        "applicability conditions are satisfied for a particular "
        "telemetry record.",
        "",
        "A rule-defined recommendation or SOP procedure is not "
        "evidence that an operational action was performed. "
        "No execution of an escalation, driver contact, cooling "
        "intervention, or route diversion is established by "
        "these evidence categories alone.",
        "",
        f"Evidence validation status: {validation_status}",
    ]

    if missing_evidence:
        lines.extend([
            "",
            "Missing required evidence categories: "
            + ", ".join(str(item) for item in missing_evidence),
            "",
            "The assessment is incomplete because the required "
            "evidence listed above was not validated.",
        ])

    return "\n".join(lines)


def build_temperature_review_fallback(
    sql_results: list[dict[str, Any]],
    validation_status: str = "unknown",
) -> str:
    """Build a conservative answer for SQL-only temperature reviews."""

    lines = [
        "# Temperature review assessment",
        "",
        *_format_sql_evidence(sql_results),
        "",
        "## Temperature review conclusion",
        "",
        "The retrieved records are temperature review candidates, "
        "not confirmed fresh-perishable breaches.",
        "",
    ]

    cargo_category_available = _has_nonempty_evidence_field(
        sql_results,
        "cargo_category",
    )

    if not cargo_category_available:
        lines.extend([
            "Cargo category unavailable in the retrieved evidence.",
            "SOP applicability unverified.",
            "",
            "A confirmed fresh-perishable breach cannot be established "
            "because the cargo category is unavailable and no official "
            "SOP section was retrieved during this conversation turn.",
        ])
    else:
        lines.extend([
            "Cargo-category evidence is present in the retrieved records. "
            "However, no official SOP section was retrieved during this "
            "conversation turn.",
            "",
            "A confirmed fresh-perishable breach cannot be established "
            "without current-turn SOP evidence.",
        ])

    lines.extend([
        "",
        "No SOP-specific threshold or dispatcher procedure is asserted "
        "in this response.",
        "",
        f"Evidence validation status: {validation_status}",
    ])

    return "\n".join(lines)


def _rule_status_is_present(
    answer: str,
    rule_id: str,
    status: str,
) -> bool:
    """Check the expected status only within its own rule entry.

    Normalize Unicode dashes and whitespace so typographic
    formatting returned by an LLM does not cause false failures.
    """

    dash_translation = str.maketrans({
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
    })

    normalized_answer = answer.translate(dash_translation)
    normalized_answer = re.sub(r"\s+", " ", normalized_answer)

    normalized_rule_id = rule_id.translate(dash_translation)

    rule_pattern = r"\b[A-Z][A-Z0-9]*-\d+\b"
    rule_matches = list(
        re.finditer(rule_pattern, normalized_answer)
    )

    target_matches = [
        match
        for match in rule_matches
        if match.group(0).casefold()
        == normalized_rule_id.casefold()
    ]

    if not target_matches:
        return False

    # Accept either the canonical underscore or whitespace
    # between status components, e.g. not_evaluable/not evaluable.
    status_pattern = re.escape(status).replace(
        "_",
        r"[\s_]+",
    )

    expected_status = re.compile(
        r"(?<![A-Za-z0-9_])"
        + status_pattern
        + r"(?![A-Za-z0-9_])",
        flags=re.IGNORECASE,
    )

    for target in target_matches:
        following_rules = [
            match
            for match in rule_matches
            if match.start() > target.start()
        ]

        segment_end = (
            following_rules[0].start()
            if following_rules
            else len(normalized_answer)
        )

        rule_segment = normalized_answer[
            target.start():segment_end
        ]

        if expected_status.search(rule_segment):
            return True

    return False


def _has_nonempty_evidence_field(
    records: list[dict[str, Any]],
    field_name: str,
) -> bool:
    """Check current-turn evidence, including nested evidence objects."""

    def contains_value(value: Any) -> bool:
        if isinstance(value, dict):
            for key, item in value.items():
                if (
                    str(key).casefold() == field_name.casefold()
                    and item is not None
                    and str(item).strip()
                ):
                    return True

                if contains_value(item):
                    return True

        elif isinstance(value, list):
            return any(contains_value(item) for item in value)

        return False

    return any(contains_value(record) for record in records)



def _has_sop_applicability_claim(answer: str) -> bool:
    """Detect claims that a retrieved SOP governs a specific record."""

    patterns = [
        r"\b(?:this|the)\s+(?:telemetry\s+)?"
        r"(?:record|entry|shipment|load)\s+"
        r"(?:is|appears to be)\s+"
        r"(?:covered|governed|eligible|subject to)\b",

        r"\b(?:the\s+)?(?:retrieved\s+)?SOP"
        r"(?:\s+Section\s+\d+[A-Za-z]?)?\s+"
        r"(?:applies|is applicable)\s+"
        r"to\s+(?:this|the)\s+"
        r"(?:telemetry\s+)?(?:record|entry|shipment|load)\b",

        r"\bthis\s+(?:record|telemetry)\s+"
        r"(?:qualifies|meets the criteria)\s+"
        r"(?:for|under)\s+(?:the\s+)?SOP\b",
    ]

    return any(
        re.search(pattern, answer, flags=re.IGNORECASE)
        for pattern in patterns
    )



def _has_positive_execution_claim(answer: str) -> bool:
    """Detect positive action-execution claims while respecting negation."""

    patterns = [
        r"\b(?:was|were|has been|have been|had been)\s+"
        r"(?:successfully\s+)?"
        r"(?:diverted|rerouted|restarted|escalated|suspended|"
        r"contacted|notified)\b",

        r"\b(?:dispatcher|team|operator|system)\s+"
        r"(?:has\s+|have\s+|had\s+)?"
        r"(?:successfully\s+)?"
        r"(?:diverted|rerouted|restarted|escalated|suspended|"
        r"contacted|notified)\b",

        r"\b(?:action|diversion|restart|escalation|notification)\s+"
        r"(?:was|has been|have been)\s+"
        r"(?:completed|executed|performed)\b",
    ]

    negative_evidence_patterns = [
        r"\b(?:no|not|never)\s+"
        r"(?:reliable\s+|available\s+|current\s+)?"
        r"(?:evidence|record|proof|indication)\b",

        r"\b(?:no|not|never)\s+"
        r"(?:execution|completion|performance)\b",
    ]

    sentence_boundaries = ".!?;,\n"

    for pattern in patterns:
        for match in re.finditer(
            pattern,
            answer,
            flags=re.IGNORECASE,
        ):
            clause_start = max(
                answer.rfind(char, 0, match.start())
                for char in sentence_boundaries
            )

            prefix = answer[clause_start + 1:match.start()]

            # Do not interpret statements about missing evidence
            # as claims that an operational action occurred.
            if any(
                re.search(
                    negative_pattern,
                    prefix,
                    flags=re.IGNORECASE,
                )
                for negative_pattern in negative_evidence_patterns
            ):
                continue

            # Preserve the existing protection against direct negation.
            if re.search(
                r"\b(?:no|not|never|without)\b"
                r"(?:\W+\w+){0,5}\W*$",
                prefix,
                flags=re.IGNORECASE,
            ):
                continue

            return True

    return False


def validate_final_answer(
    answer: str,
    rule_results: list[dict[str, Any]],
    evaluation_only: bool = False,
    sql_results: list[dict[str, Any]] | None = None,
    sop_results: list[dict[str, Any]] | None = None,
) -> list[str]:
    """
    Return grounding issues that require a conservative fallback.

    An empty list means these checks found no issue.
    """

    issues = []
    sql_results = sql_results or []
    sop_results = sop_results or []

    # Telemetry rows must not be presented as verified shipments.
    shipment_claims = [
        r"\bhigh[- ]risk\s+shipments?\b",
        r"\bdelayed\s+shipments?\b",
        r"\btemperature[- ]breach\s+shipments?\b",
        r"\btelemetry\s+(?:shows|identifies|confirms)\s+"
        r".{0,80}\bshipments?\b",
    ]

    if any(
        re.search(pattern, answer, flags=re.IGNORECASE | re.DOTALL)
        for pattern in shipment_claims
    ):
        issues.append(
            "The answer may incorrectly describe telemetry "
            "records as verified shipments."
        )

    # A rule's exact status must be retained in the final answer.
    for evaluation in rule_results:
        for rule in evaluation.get("rule_results", []):
            if not isinstance(rule, dict):
                continue

            rule_id = str(rule.get("rule_id", "")).strip()
            status = str(rule.get("status", "")).strip()

            if rule_id and status and not _rule_status_is_present(
                answer,
                rule_id,
                status,
            ):
                issues.append(
                    f"The exact status for {rule_id} "
                    f"({status}) is missing or detached from the rule."
                )

    # A retrieved section does not prove that it applies to a record.
    if _has_sop_applicability_claim(answer):
        sop_text = " ".join(
            str(record.get("content", ""))
            for record in sop_results
            if isinstance(record, dict)
        ).casefold()

        if (
            "temperature" in sop_text
            or "fresh perishables" in sop_text
            or "section 1" in sop_text
        ) and not _has_nonempty_evidence_field(
            sql_results + rule_results,
            "cargo_category",
        ):
            issues.append(
                "The answer asserts SOP applicability without "
                "current-turn cargo_category evidence."
            )

        if (
            "port congestion" in sop_text
            or "diversion" in sop_text
            or "section 2" in sop_text
        ) and not _has_nonempty_evidence_field(
            sql_results + rule_results,
            "port_name",
        ):
            issues.append(
                "The answer asserts SOP applicability without "
                "current-turn port_name evidence."
            )

    # Available tools evaluate and retrieve evidence; they do not execute
    # operational actions. Do not mistake recommendations for execution.
    if _has_positive_execution_claim(answer):
        issues.append(
            "The answer claims an operational action was executed, "
            "but current tools provide no action-execution evidence."
        )

    # Evaluation-only answers must not introduce unsolicited advice.
    if evaluation_only:
        recommendation_patterns = [
            r"\bI recommend\b",
            r"\bwe recommend\b",
            r"\brecommended next steps\b",
            r"\byou should\s+(?:escalate|divert|contact|restart)\b",
            r"\bnext steps are to\b",
            r"\bmust\s+(?:escalate|divert|contact|restart)\b",
            r"\bescalation candidate\s*:",
            r"\brecommended action\s*:",
        ]

        if any(
            re.search(pattern, answer, flags=re.IGNORECASE)
            for pattern in recommendation_patterns
        ):
            issues.append(
                "The evaluation-only answer contains an "
                "unsolicited operational recommendation."
            )

    return issues

def strip_unsupported_citation_markers(answer: str) -> str:
    """Remove only explicit source-marker formats."""
    patterns = [
        r"【\s*source\s*:[^】]*】",
        r"\[\s*source\s*:[^\]]*\]",
        r"§\s*source\s*:[^§]*§",
    ]

    cleaned = answer

    for pattern in patterns:
        cleaned = re.sub(
            pattern,
            "",
            cleaned,
            flags=re.IGNORECASE,
        )

    return cleaned.strip()
