from pydantic import BaseModel, ConfigDict

class PDFSection(BaseModel):
  model_config = ConfigDict(frozen=True)
  
  title: str
  content: str

class ParsedPDF(BaseModel):
  model_config = ConfigDict(frozen=True)

  sections: list[PDFSection]
  raw_text: str
  source: str
