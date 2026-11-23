
from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.core.config import get_settings


EXPECTED_EMBEDDING_DIMENSION = 384


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    """Load and cache the local sentence-transformer model."""

    settings = get_settings()

    model = SentenceTransformer(
        settings.embedding_model
    )

    actual_dimension = model.get_sentence_embedding_dimension()

    if actual_dimension != EXPECTED_EMBEDDING_DIMENSION:
        raise ValueError(
            "Unexpected embedding dimension. "
            f"Expected {EXPECTED_EMBEDDING_DIMENSION}, "
            f"received {actual_dimension}."
        )

    return model


def generate_embeddings(
    texts: list[str],
) -> list[list[float]]:
    """Generate normalized embeddings for input texts."""

    if not texts:
        raise ValueError(
            "Cannot generate embeddings for an empty text list."
        )

    if not all(
        isinstance(text, str) and text.strip()
        for text in texts
    ):
        raise ValueError(
            "Every embedding input must be a non-empty string."
        )

    model = get_embedding_model()

    vectors = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    return vectors.tolist()
