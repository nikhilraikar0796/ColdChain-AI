
from app.rag.document_loader import (
    load_sop_document,
    split_sop_document,
)
from app.rag.vector_store import build_vector_store


def main():
    print("========== BUILD SOP VECTOR STORE ==========")

    document = load_sop_document()
    chunks = split_sop_document(document)

    print("SOP chunks loaded:", len(chunks))

    build_vector_store(chunks)

    print("FAISS vector store created successfully.")

    print("\nBUILD SOP VECTOR STORE: PASS")


if __name__ == "__main__":
    main()
