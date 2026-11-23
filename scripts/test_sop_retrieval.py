
from app.rag.vector_store import search_vector_store


TEST_CASES = [
    {
        "question": (
            "What should the dispatcher do when "
            "fresh perishable cargo exceeds 4 degrees Celsius?"
        ),
        "expected_section": 1,
        "expected_term": "auxiliary cooling unit",
    },
    {
        "question": (
            "Where should shipments be diverted when "
            "Los Angeles port congestion is above 7?"
        ),
        "expected_section": 2,
        "expected_term": "Inland Empire Overflow Depot",
    },
    {
        "question": (
            "Who should receive an escalation when "
            "a shipment is High Risk and delay probability "
            "exceeds 65 percent?"
        ),
        "expected_section": 3,
        "expected_term": "Tier 2 Logistics Manager",
    },
]


def main():
    print("========== SOP SEMANTIC RETRIEVAL TEST ==========")

    for test_number, test_case in enumerate(
        TEST_CASES,
        start=1,
    ):
        question = test_case["question"]

        print(f"\nTEST CASE {test_number}")
        print("Question:", question)

        results = search_vector_store(
            query=question,
            top_k=3,
        )

        if not results:
            raise AssertionError(
                "No SOP documents were retrieved."
            )

        best_result = results[0]

        print(
            "Retrieved section:",
            best_result.metadata["section_number"],
        )
        print(
            "Section title:",
            best_result.metadata["section_title"],
        )
        print(
            "Similarity score:",
            round(
                best_result.metadata["similarity_score"],
                4,
            ),
        )

        print("Retrieved content:")
        print(best_result.page_content)

        if (
            best_result.metadata["section_number"]
            != test_case["expected_section"]
        ):
            raise AssertionError(
                "Incorrect SOP section retrieved."
            )

        if test_case["expected_term"].lower() not in (
            best_result.page_content.lower()
        ):
            raise AssertionError(
                "Expected SOP content was not found."
            )

        print("RESULT: PASS")

    print("\nALL SOP RETRIEVAL TESTS: PASS")


if __name__ == "__main__":
    main()
