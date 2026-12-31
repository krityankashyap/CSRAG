from uuid import UUID

from app.config.settings import Settings
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams


class VectorRepository:
  """To store chunks in a vector DB backed by Qdrant"""
  def __init__(self,
               *,
               collection_name,
               client,
               search_k,
               embedding_model) -> None:
    self.collection_name = collection_name
    self.client = client
    self.search_k = search_k
    self.embedding_model = embedding_model

    self.store = QdrantVectorStore(
        client=self.client,
        collection_name=self.collection_name,
        embeddings=self.embedding_model,
    )

  @classmethod
  def from_settings(cls, settings: Settings) -> "VectorRepository":
    return cls(
        collection_name=settings.csrag_qdrant_collection,
        client=QdrantClient(url=settings.qdrant_url),
        search_k=settings.csrag_search_k,
        embedding_model=OpenAIEmbeddings(
            model=settings.csrag_embedding_model,
            api_key=settings.openai_api_key,
        ),
    )

  def _ensure_collection(self) -> None:
    """Create the Qdrant collection (sized to the embedding model) if missing."""
    if self.client.collection_exists(self.collection_name):
      return

    size = len(self.embedding_model.embed_query("dimension probe"))
    self.client.create_collection(
        collection_name=self.collection_name,
        vectors_config=VectorParams(size=size, distance=Distance.COSINE),
    )

  def upsert(self, document_id: UUID, documents: list[Document]) -> list[str]:
    """Add chunk Documents to the vector store, tagged with their document_id."""
    if not documents:
      return []

    self._ensure_collection()
    for document in documents:
      document.metadata["document_id"] = str(document_id)
    return self.store.add_documents(documents)
  
  def search(self, query: str) -> list[Document]:
    return self.store.similarity_search(query, k=self.search_k)
  
  def delete(self, document_id: UUID) -> None:
    """Delete all chunks associated with a document_id"""
    self._ensure_collection()
    self.store.delete_by_metadata({"document_id": str(document_id)})
