from chonkie import RecursiveChunker, MarkdownChef, RecursiveLevel, RecursiveRules, TableChunker, OverlapRefinery
from app.config.settings import Settings

from langchain_core.documents import Document

class SectionChunker:
  """Keep each section intact and unless it is too big to chunk"""

  def __init__(self, chunk_size: int, chunk_overlap: int):
    if chunk_size < 1 or chunk_overlap < 0:
      raise ValueError("chunk_size must be >= 1 and chunk_overlap must be >= 0")
    
    if chunk_overlap >= chunk_size:
      raise ValueError("chunk_overlap must be less than chunk_size")
    
    self.chunk_size= chunk_size
    self.chunk_overlap= chunk_overlap
    self.chef = MarkdownChef(tokenizer="word")
    self.text= RecursiveChunker(
      tokenizer= self.chef,
      rules= [],
      chunk_overlap= self.chunk_overlap,
      chunk_size= self.chunk_size
    )
    self.table= TableChunker(
      tokenizer= self.chef,
      chunk_overlap= self.chunk_overlap,
      chunk_size= self.chunk_size
    )
    self.overlap= OverlapRefinery(  # Refine chunks to ensure overlap is respected
      tokenizer= self.chef,
      chunk_overlap= self.chunk_overlap,
      method= "prefix",
      merge= False,     # Do not merge chunks, just refine them
      inplace=False     # Return new chunks instead of modifying the original ones
    )

  @classmethod
  def from_settings(cls, settings: Settings) -> "SectionChunker":
    return cls(
      chunk_size=settings.csrag_max_chunk_size,
      chunk_overlap=settings.csrag_chunk_overlap_words
    )
  

def _documents(text: str, title: str, source: str) -> Document:
  return Document(
    page_content=text,
    metadata={
      "title": title,
      "source": source
    }
  )

def _collapse_padding(text: str) -> str:
  return "\n".join(line.strip() for line in text.splitlines() if line.strip())

def _with_title(text: str, title: str) -> str:
  """Add a title to the text if it is not already present."""
  if not title:
    return text
  if text.startswith(title):
    return text
  return f"{title}\n{text}"


def _word_count(text: str) -> int:
  """Count words in a string."""
  return len(text.split())
