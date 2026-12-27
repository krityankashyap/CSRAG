from chonkie import RecursiveChunker, MarkdownChef, RecursiveLevel, RecursiveRules, TableChunker, OverlapRefinery
from app.config.settings import Setting

class SectionChunker:
  """Keep each section intact and unless it is too big to chunk"""

  def __init__(self, chunk_size: int, chunk_overlap: int):
    if self.chunk_size < 1 or self.chunk_overlap < 0:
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
  def from_settings(cls, settings: Setting) -> "SectionChunker":
    return cls(
      chunk_size=settings.chunk_size,
      chunk_overlap=settings.chunk_overlap
    )
