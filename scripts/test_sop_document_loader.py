
from app.rag.document_loader import (
    load_sop_document,
    split_sop_document,
)


def main():
    print("========== SOP DOCUMENT LOADER TEST ==========")

    document = load_sop_document()

    print("Document loaded successfully.")
    print("Source:", document.metadata["source"])
    print("Version:", document.metadata["version"])
    print("Characters:", len(document.page_content))

    chunks = split_sop_document(document)

    print("\n========== GENERATED SOP CHUNKS ==========")
    print("Total chunks:", len(chunks))

    for chunk in chunks:
        print("\n" + "=" * 60)
        print("Chunk ID:", chunk.metadata["chunk_id"])
        print("Start index:", chunk.metadata["start_index"])
        print("Characters:", len(chunk.page_content))
        print("Content:")
        print(chunk.page_content)

    if not chunks:
        raise AssertionError("No SOP chunks were generated.")

    required_terms = [
        "Fresh Perishables",
        "Inland Empire Overflow Depot",
        "Tier 2 Logistics Manager",
    ]

    combined_content = "\n".join(
        chunk.page_content for chunk in chunks
    )

    for term in required_terms:
        if term not in combined_content:
            raise AssertionError(
                f"Important SOP content missing: {term}"
            )

    print("\nSOP DOCUMENT LOADER TEST: PASS")


if __name__ == "__main__":
    main()
