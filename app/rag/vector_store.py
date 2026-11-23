
import json
from pathlib import Path

import faiss
import numpy as np

from langchain_core.documents import Document

from app.core.config import get_settings
from app.rag.embeddings import generate_embeddings


METADATA_FILENAME = "metadata.json"
INDEX_FILENAME = "sop.index"


def build_vector_store(
    documents: list[Document],
) -> None:
    """Build and persist a local FAISS index."""

    if not documents:
        raise ValueError(
            "Cannot build a vector store without documents."
        )

    settings = get_settings()

    texts = [
        document.page_content
        for document in documents
    ]

    embeddings = generate_embeddings(texts)

    vectors = np.asarray(
        embeddings,
        dtype=np.float32,
    )

    dimension = vectors.shape[1]

    index = faiss.IndexFlatIP(dimension)
    index.add(vectors)

    vector_store_path = settings.vector_store_path
    vector_store_path.mkdir(
        parents=True,
        exist_ok=True,
    )

    index_path = vector_store_path / INDEX_FILENAME
    metadata_path = vector_store_path / METADATA_FILENAME

    faiss.write_index(
        index,
        str(index_path),
    )

    metadata = [
        {
            "page_content": document.page_content,
            "metadata": document.metadata,
        }
        for document in documents
    ]

    metadata_path.write_text(
        json.dumps(
            metadata,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def load_vector_store():
    """Load the persisted FAISS index and metadata."""

    settings = get_settings()

    index_path = (
        settings.vector_store_path / INDEX_FILENAME
    )

    metadata_path = (
        settings.vector_store_path / METADATA_FILENAME
    )

    if not index_path.exists() or not metadata_path.exists():
        raise FileNotFoundError(
            "FAISS index or metadata file not found. "
            "Build the vector store first."
        )

    index = faiss.read_index(str(index_path))

    metadata = json.loads(
        metadata_path.read_text(encoding="utf-8")
    )

    if index.ntotal != len(metadata):
        raise ValueError(
            "FAISS index and metadata record counts do not match."
        )

    return index, metadata


def search_vector_store(
    query: str,
    top_k: int = 3,
) -> list[Document]:
    """Retrieve the most relevant SOP chunks."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if isinstance(top_k, bool) or not isinstance(top_k, int):
        raise ValueError("top_k must be an integer.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    index, metadata = load_vector_store()

    query_vector = np.asarray(
        generate_embeddings([query]),
        dtype=np.float32,
    )

    result_count = min(top_k, index.ntotal)

    scores, indices = index.search(
        query_vector,
        result_count,
    )

    results = []

    for score, result_index in zip(
        scores[0],
        indices[0],
    ):
        if result_index < 0:
            continue

        record = metadata[int(result_index)]

        results.append(
            Document(
                page_content=record["page_content"],
                metadata={
                    **record["metadata"],
                    "similarity_score": float(score),
                },
            )
        )

    return results
