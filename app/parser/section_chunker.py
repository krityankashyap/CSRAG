from chonkie import RecursiveChunker, MarkdownChef, RecursiveLevel, RecursiveRules, TableChunker, OverlapRefinery
from app.config.settings import Settings

from langchain_core.documents import Document

_WHOLE_SECTION_WORD_COUNT= 100
_RULES = RecursiveRules(
    levels=[
        RecursiveLevel(delimiters=["\n\n", "\n"]), # paragraph breaks and new lines
        RecursiveLevel(delimiters=[". ", "! ", "?"]), # sentence breaks
        RecursiveLevel(whitespace=True), # whitespace only 
        RecursiveLevel() # hard tokens
    ]
)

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
      tokenizer= "word",
      rules= _RULES,
      chunk_size= self.chunk_size
    )
    self.table= TableChunker(
      tokenizer= "word",
      chunk_size= self.chunk_size
    )
    self.overlap= OverlapRefinery(  # Refine chunks to expose overlap as prefix context
      tokenizer= "word",
      context_size= self.chunk_overlap,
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

  def _split(self, content: str) -> list[str]:
    """Split a markdown section into chunks, preserving reading order.

    MarkdownChef separates the content into text chunks and tables, each
    carrying a start_index. We merge both streams, sort by start_index so the
    original order is restored, then route tables to _split_table and text to
    _split_text.
    """
    document = self.chef.parse(content)

    # (start_index, is_table, text) for every block, text first then tables.
    blocks: list[tuple[int, bool, str]] = [
      (chunk.start_index, False, chunk.text) for chunk in document.chunks
    ]
    blocks.extend(
      (table.start_index, True, table.content) for table in document.tables
    )
    blocks.sort(key=lambda block: block[0])

    results: list[str] = []
    for _start_index, is_table, text in blocks:
      if is_table:
        results.extend(self._split_table(text))
      else:
        results.extend(self._split_text(text))
    return results

  def _split_table(self, table: str) -> list[str]:
    """Split a table into chunks based on the chunk size and overlap."""
    collapsed = _collapse_padding(table)
    return [chunk.text.strip() for chunk in self.table.chunk(collapsed) if chunk.text.strip()]

  def _split_text(self, text: str) -> list[str]:
    """Chunk text, keeping it whole when it fits the word limit.

    Collapses padding first; returns [] when nothing is left. If the collapsed
    text is within the chunk-size word limit it is returned as a single chunk;
    otherwise it is recursively chunked and overlap-refined, and each chunk is
    returned with its prefix overlap (chunk.context) prepended.
    """
    collapsed = _collapse_padding(text)
    if not collapsed:
      return []

    if _word_count(collapsed) <= self.chunk_size:
      return [collapsed]

    # OverlapRefinery(method="prefix") stores each chunk's overlap on chunk.context.
    chunks = self.overlap.refine(self.text.chunk(collapsed))

    results: list[str] = []
    for chunk in chunks:
      prefix = chunk.context if getattr(chunk, "context", None) else ""
      combined = (f"{prefix} {chunk.text}" if prefix else chunk.text).strip()
      if combined:
        results.append(combined)
    return results

  def _doc_creator(self, content: str, title: str, source: str) -> list[Document]:
    """Wrap a section as langchain Documents.

    Empty sections yield no documents. Small sections are kept whole as a
    single Document; larger ones are split into titled parts, each labelled
    "<title> (Part N)".
    """
    collapsed = _collapse_padding(content)
    if not collapsed:
      return []

    section_context = f"Section: {title} \n\n {collapsed}"
    if _word_count(collapsed) <= _WHOLE_SECTION_WORD_COUNT:
      return [_document(section_context, title, source)]

    return [
      _document(_with_title(part, title), f"{title} (Part {index})", source)
      for index, part in enumerate(self._split(section_context), 1)
    ]



def _document(text: str, title: str, source: str) -> Document:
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
