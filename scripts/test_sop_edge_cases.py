
from app.rag.tools import (
    search_cold_chain_sop,
    MIN_SOP_SIMILARITY,
)


TEST_CASES = [
    {
        "question": "What is the company's employee leave policy?",
        "expected_sections": set(),
    },
    {
        "question": "What is the minimum fuel level required for a vehicle?",
        "expected_sections": set(),
    },
    {
        "question": "Explain the temperature breach procedure.",
        "expected_sections": {1},
    },
    {
        "question": "Explain the Inland Empire Overflow Depot diversion procedure.",
        "expected_sections": {2},
    },
    {
        "question": "Who is responsible for Tier 2 escalation?",
        "expected_sections": {3},
    },
]


def main():
    print("========== SOP EDGE CASE TEST ==========")
    print(f"Minimum similarity: {MIN_SOP_SIMILARITY}")

    passed = 0

    for number, test_case in enumerate(TEST_CASES, start=1):
        results = search_cold_chain_sop.invoke(
            {
                "query": test_case["question"],
                "limit": 3,
            }
        )

        actual = {
            result["section_number"]
            for result in results
        }

        expected = test_case["expected_sections"]

        print(f"\nTEST {number}")
        print(f"Question: {test_case['question']}")
        print(f"Expected: {sorted(expected)}")
        print(f"Retrieved: {sorted(actual)}")

        if actual == expected:
            print("RESULT: PASS")
            passed += 1
        else:
            print("RESULT: FAIL")

    print("\n========== SUMMARY ==========")
    print(f"Passed: {passed}/{len(TEST_CASES)}")

    if passed == len(TEST_CASES):
        print("SOP EDGE CASE TEST: PASS")
    else:
        print("SOP EDGE CASE TEST: FAIL")


if __name__ == "__main__":
    main()
