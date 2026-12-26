"""Chunking via chonkie, tokenized with the embedding model's tokenizer.

Using the embedding model's own tokenizer means `chunk_size` is expressed in the
tokens the embedder actually sees, so chunks never overflow its context window.
"""
from functools import lru_cache

from chonkie import RecursiveChunker

from app.config.settings import get_settings


@lru_cache
def _get_chunker() -> RecursiveChunker:
    settings = get_settings()
    return RecursiveChunker(
        tokenizer=settings.embedding_model,
        chunk_size=settings.chunk_size,
    )


def chunk_text(text: str) -> list[str]:
    """Split text into chunk strings; empty/whitespace input yields no chunks."""
    if not text or not text.strip():
        return []
    return [chunk.text for chunk in _get_chunker().chunk(text)]
