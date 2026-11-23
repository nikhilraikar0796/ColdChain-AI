
from app.rag.tools import (
    search_cold_chain_sop,
    MIN_SOP_SIMILARITY,
)


TEST_CASES = [
    {
        "question": (
            "What should the dispatcher do when fresh "
            "perishable cargo exceeds 4 degrees Celsius?"
        ),
        "expected_sections": {1},
    },
    {
        "question": (
            "Where should shipments be diverted when "
            "Los Angeles port congestion exceeds 7?"
        ),
        "expected_sections": {2},
    },
    {
        "question": (
            "Who should receive an escalation when a shipment "
            "is High Risk and delay probability exceeds 65 percent?"
        ),
        "expected_sections": {3},
    },
    {
        "question": (
            "What should the dispatcher do when fresh perishable "
            "cargo exceeds 4 degrees Celsius, and when should the "
            "shipment be escalated to the Tier 2 Logistics Manager?"
        ),
        "expected_sections": {1, 3},
    },
    {
        "question": (
            "What actions are required when Los Angeles port "
            "congestion exceeds 7 and the shipment is classified "
            "as High Risk with delay probability above 65 percent?"
        ),
        "expected_sections": {2, 3},
    },
]


def main():
    print("========== SOP RELEVANCE FILTER TEST ==========")
    print(f"Minimum similarity: {MIN_SOP_SIMILARITY}")

    passed = 0

    for number, test_case in enumerate(TEST_CASES, start=1):
        question = test_case["question"]
        expected = test_case["expected_sections"]

        results = search_cold_chain_sop.invoke(
            {
                "query": question,
                "limit": 3,
            }
        )

        # Validate similarity threshold.
        for result in results:
            if result["similarity_score"] < MIN_SOP_SIMILARITY:
                raise AssertionError(
            "Retrieved result is below the minimum similarity threshold."
        )

        # Validate maximum result limit.
        if len(results) > 3:
            raise AssertionError(
            f"Expected at most 3 results, got {len(results)}."
        )

        actual = {
            result["section_number"]
            for result in results
}

        print(f"\nTEST CASE {number}")
        print(f"Question: {question}")
        print(f"Expected sections: {sorted(expected)}")
        print(f"Retrieved sections: {sorted(actual)}")

        for result in results:
            print(
                f"Section {result['section_number']}: "
                f"{result['similarity_score']:.4f}"
            )

        if actual == expected:
            print("RESULT: PASS")
            passed += 1
        else:
            print("RESULT: FAIL")

    print("\n========== SUMMARY ==========")
    print(f"Passed: {passed}/{len(TEST_CASES)}")

    if passed == len(TEST_CASES):
        print("SOP RELEVANCE FILTER: PASS")
    else:
        print("SOP RELEVANCE FILTER: NEEDS INVESTIGATION")


if __name__ == "__main__":
    main()
