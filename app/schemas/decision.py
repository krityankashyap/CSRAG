from typing import Literal

from pydantic import BaseModel, ConfigDict

Verdict = Literal["correct", "incorrect", "ambiguous"]

class RetrivalDecision(BaseModel):
  """CSRAG retrival gate result: whether the query needs the documents or not"""
  model_config = ConfigDict(frozen=True)

  needs_retrival= bool
  probability: float | None
  refused: bool


class ChunkGrade(BaseModel):
  """CRAG chunk grade result: whether the chunk is relevant to the query or not"""

  model_config = ConfigDict(frozen=True)

  probability: float | None
  refused: bool
  indexed: int

class GradeResult(BaseModel):
  """CRAG chunk grade result: distill-content result : Whether one sentence is kept"""

  model_config = ConfigDict(frozen=True)

  gradeResult: list[ChunkGrade]
  max_probability: float | None
  verdict: Verdict

