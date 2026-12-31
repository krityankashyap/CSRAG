from app.schemas.decision import ChunkGrade, SupportLabel, Verdict

_MAX_QUESTION= 400 # Batch size for decision api
_RETRIVAL_THRESHOLD= 0.5 # SRAG retreival gate: probability needed to retrieve
_REFUSED_CHUNK_PROBABILITY= 0.5 # CRAG grade-chunk: refushed chunk will be marked ambigious
_SUPPORT_LABELS= tuple(SupportLabel) = ("supported", "unsupported", "ambiguous") # SRAG support-check: support label
_SUPPORT_CHOICES= [ # SRAG
  
  {
    "value": "supported",
    "description": "Every claim in the answer is grounded in the provided content"
  },

  {
    "value": "unsupported",
    "description": "At least one claim in the answer is not grounded in the provided content"
  },

  {
    "value": "ambiguous",
    "description": "The answer is ambiguous, and it's unclear whether it is grounded in the provided content"
  }
]

class DecisionGateway:
  """CRAG and SRAG gates backed by OpenAI Decision API."""

  

def _predicate_probability(answer: object) -> float | None:
  """Extract the probability from the answer object, if available."""
  
  if answer is None or getattr(answer, "type", None) != "predicate":
    return None
  
  probability= getattr(answer, "probability", None)
  if probability is None:
    return None
  
  return float(probability)

def _chunk_grade(index: int, answer: object) -> ChunkGrade:
  """Convert an answer object to a ChunkGrade instance."""
  
  probability= _predicate_probability(answer)
  if probability is None:
    return ChunkGrade(probability=None, refused=True, indexed=index)
  
  return ChunkGrade(probability=probability, refused=False, indexed=index)

def _choice_label(answer: object) -> SupportLabel:
  """Extract the support label from the answer object, if available."""
  
  if answer is None or getattr(answer, "type", None) != "choice":
    return None
  
  choice= getattr(answer, "choice", None)
  if choice is None:
    return None
  if choice in _SUPPORT_LABELS:
    return choice
  return None

def _verdict(max_probability:float, *, correct_threshold: float, incorrect_threshold: float) -> Verdict:
  if max_probability is None:
    return "ambiguous"
  
  if max_probability >= correct_threshold:
    return "correct"
  
  if max_probability < incorrect_threshold:
    return "incorrect"
  
  else:
    return "ambiguous"
  
def _query_input_answer(query: str, answer: str) -> str:
  """Format the query and answer into a single string for input to the decision API."""
  
  return f"Query: {query}\nAnswer: {answer}"

def _support_input(query: str, answer: str, context: str) -> str:
  """Format the query, answer, and context into a single string for input to the support-check API."""
  
  return f"Query: {query}\nAnswer: {answer}\nContext: {context}"

  