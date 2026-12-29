from app.config.settings import Settings
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient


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
        embedding_model=HuggingFaceEmbeddings(model_name=settings.csrag_embedding_model),
    )
