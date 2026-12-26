"""Qdrant vector store access (raw qdrant-client, no LangChain)."""
import uuid
from functools import lru_cache
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.config.settings import get_settings
from app.services.embedding_service import embed_texts, embedding_dimension


@lru_cache
def get_qdrant_client() -> QdrantClient:
    """Return a process-wide cached Qdrant client."""
    return QdrantClient(url=get_settings().qdrant_url)


class VectorStoreRepository:
    def __init__(self, collection_name: str | None = None) -> None:
        self.collection_name = collection_name or get_settings().qdrant_collection
        self.client = get_qdrant_client()

    def ensure_collection(self) -> None:
        """Create the collection sized to the embedding model if it is missing."""
        if not self.client.collection_exists(self.collection_name):
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=embedding_dimension(),
                    distance=Distance.COSINE,
                ),
            )

    def add_chunks(self, chunks: list[dict[str, Any]]) -> int:
        """Embed and upsert chunk records. Each chunk must carry a 'text' field.

        The whole chunk dict becomes the point payload, so metadata (title,
        document_id, source) is retrievable alongside the vector.
        """
        if not chunks:
            return 0
        self.ensure_collection()
        vectors = embed_texts([chunk["text"] for chunk in chunks])
        points = [
            PointStruct(id=str(uuid.uuid4()), vector=vector, payload=chunk)
            for chunk, vector in zip(chunks, vectors)
        ]
        self.client.upsert(collection_name=self.collection_name, points=points)
        return len(points)

    def search(self, query: str, k: int = 5) -> list[Any]:
        """Return the k most similar points (each has .id, .score, .payload)."""
        vector = embed_texts([query])[0]
        result = self.client.query_points(
            collection_name=self.collection_name,
            query=vector,
            limit=k,
            with_payload=True,
        )
        return result.points

    def delete_document(self, document_id: str) -> None:
        """Delete every chunk belonging to one document (by payload match)."""
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=document_id),
                    )
                ]
            ),
        )

    def delete_collection(self) -> None:
        """Drop the entire collection (useful in tests)."""
        self.client.delete_collection(self.collection_name)
