"""HuggingFace sentence-transformers embeddings (local, no API key)."""
from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.config.settings import get_settings


@lru_cache
def get_embedding_model() -> SentenceTransformer:
    """Load and cache the embedding model once per process."""
    return SentenceTransformer(get_settings().embedding_model)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a list of texts into normalized vectors (cosine-ready)."""
    if not texts:
        return []
    model = get_embedding_model()
    vectors = model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
    return [vector.tolist() for vector in vectors]


def embedding_dimension() -> int:
    """Return the model's output vector dimension."""
    return int(get_embedding_model().get_sentence_embedding_dimension())
