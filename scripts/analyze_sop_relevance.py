
from app.rag.vector_store import search_vector_store


TEST_QUESTIONS = [
    "What should the dispatcher do when fresh perishable cargo exceeds 4 degrees Celsius?",

    "Where should shipments be diverted when Los Angeles port congestion exceeds 7?",

    "Who should receive an escalation when a shipment is High Risk and delay probability exceeds 65 percent?",

    "Explain the Inland Empire Overflow Depot diversion procedure.",

    "Who is responsible for Tier 2 escalation?",

    "What is the company's employee leave policy?",

    "What is the minimum fuel level required for a vehicle?",

    "What should the dispatcher do when fresh perishable cargo exceeds 4 degrees Celsius, and when should the shipment be escalated to the Tier 2 Logistics Manager?",

    "What actions are required when Los Angeles port congestion exceeds 7 and the shipment is classified as High Risk with delay probability above 65 percent?"
]


def main():
    print("========== SOP RELEVANCE ANALYSIS ==========")

    for number, question in enumerate(
        TEST_QUESTIONS,
        start=1,
    ):
        print("\n" + "=" * 60)
        print(f"QUESTION {number}")
        print(question)

        results = search_vector_store(
            query=question,
            top_k=3,
        )

        print("\nRETRIEVAL RANKING:")

        for rank, document in enumerate(
            results,
            start=1,
        ):
            metadata = document.metadata

            print(
                f"\nRank: {rank}"
                f"\nSection: {metadata['section_number']}"
                f"\nTitle: {metadata['section_title']}"
                f"\nSimilarity: {metadata['similarity_score']:.4f}"
            )

    print("\nSOP RELEVANCE ANALYSIS: COMPLETE")


if __name__ == "__main__":
    main()
