
import numpy as np

from app.rag.document_loader import (
    load_sop_document,
    split_sop_document,
)
from app.rag.embeddings import generate_embeddings


def main():
    print("========== SOP EMBEDDING TEST ==========")

    document = load_sop_document()
    chunks = split_sop_document(document)

    texts = [
        chunk.page_content
        for chunk in chunks
    ]

    print("SOP chunks:", len(texts))
    print("Loading local embedding model...\n")

    embeddings = generate_embeddings(texts)

    vectors = np.asarray(embeddings)

    print("========== EMBEDDING RESULTS ==========")
    print("Number of vectors:", vectors.shape[0])
    print("Vector dimensions:", vectors.shape[1])

    norms = np.linalg.norm(vectors, axis=1)

    print("Vector norms:", norms)

    if vectors.shape != (len(chunks), 384):
        raise AssertionError(
            f"Unexpected embedding shape: {vectors.shape}"
        )

    if not np.allclose(norms, 1.0, atol=1e-5):
        raise AssertionError(
            "Embedding vectors are not normalized."
        )

    if not np.isfinite(vectors).all():
        raise AssertionError(
            "Embeddings contain invalid numerical values."
        )

    print("\nSOP EMBEDDING TEST: PASS")


if __name__ == "__main__":
    main()
