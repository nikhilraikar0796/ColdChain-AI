
from app.rag.tools import search_cold_chain_sop


def main():
    print("========== SOP AGENT TOOL TEST ==========")

    question = (
        "What should the dispatcher do when fresh "
        "perishable cargo exceeds 4 degrees Celsius?"
    )

    print("\nQuestion:", question)
    print("Calling SOP retrieval tool...")

    results = search_cold_chain_sop.invoke(
        {
            "query": question,
            "limit": 3,
        }
    )

    if not results:
        raise AssertionError(
            "SOP tool returned no results."
        )

    best_result = results[0]

    print("\nRetrieved source:", best_result["source"])
    print("SOP version:", best_result["version"])
    print("Section:", best_result["section_number"])
    print("Section title:", best_result["section_title"])
    print(
        "Similarity score:",
        best_result["similarity_score"],
    )

    print("\nRetrieved SOP content:")
    print(best_result["content"])

    expected_terms = [
        "auxiliary cooling unit",
        "emergency cold-storage facility",
    ]

    for term in expected_terms:
        if term.lower() not in best_result["content"].lower():
            raise AssertionError(
                f"Expected SOP instruction missing: {term}"
            )

    if best_result["section_number"] != 1:
        raise AssertionError(
            "Incorrect SOP section retrieved."
        )

    print("\nSOP AGENT TOOL TEST: PASS")


if __name__ == "__main__":
    main()
