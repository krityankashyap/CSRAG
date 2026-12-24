from app.schemas.pdf import PDFSection

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions, TableStructureOptions
from docling.document_converter import DocumentConverter, PdfFormatOption


_HEADINGS = {"title", "section_header"}
_SKIPPED = {"page_header", "page_footer"}
_ACCEPTED_STATUS = {"success", "partially_success"}

def _page_number(item: object) -> int | None:
    """Return the page number of the item, or None if not available."""
    prov = getattr(item, "prov", None)
    if not prov:
        return None
    
    page_number = getattr(prov[0], "page_number", None)
    if isinstance(page_number, int) and not isinstance(page_number, bool):
        return page_number
    
    return None


def _label(item: object) -> str | None:
    """Return the label of the item, or None if not available."""
    label = getattr(item, "label", None)
    if label is None:
        return ""
    
    value = getattr(label, "value", None)
    return str(value).strip().lower()


def _item_text(item: object) -> str:
    """Return the item's text content, stripped, or "" if not available."""
    text = getattr(item, "text", None)
    if text is None:
        return ""
    return str(text).strip()


def _figure_text(item: object, document: object) -> str:
    caption = ""
    extract_caption = getattr(item, "caption_text", None)
    if callable(extract_caption):
        raw_caption = extract_caption(document)
        if raw_caption:
            caption = str(raw_caption).strip()

    page = _page_number(item)
    is_image = _label(item) in {"picture", "image"}

    if caption and page is not None:
        return f"figure ({page}): {caption}"
    if caption:
        return f"figure: {caption}"
    if is_image and page is not None:
        return f"figure on page {page}"
    if is_image:
        return "figure"
    return ""
    

def _table_markdown(item: object, document: object) -> str:
    export_to_markdown = getattr(item, "export_to_markdown", None)
    if not callable(export_to_markdown):
        return ""
    
    markdown = export_to_markdown(document)
    if markdown is None:
        return ""
    return str(markdown).strip()

def _sections_in_reading_order(document: object) -> list[PDFSection]:
    """Walk the document top-to-bottom, grouping content under each heading."""
    sections: list[PDFSection] = []
    title = ""           # heading of the section currently being built
    parts: list[str] = []  # content chunks collected under that heading

    def flush() -> None:
        # Commit the section being built (if it has a title or any content).
        if title or parts:
            sections.append(PDFSection(title=title, content="\n\n".join(parts)))

    # iterate_items yields items in reading order; _level (nesting depth) is unused.
    for item, _level in document.iterate_items():
        label = _label(item)

        # Drop running headers/footers — they aren't real content.
        if label in _SKIPPED:
            continue

        # A heading closes the current section and starts a new one.
        if label in _HEADINGS:
            flush()
            title = _item_text(item)
            parts = []
            continue

        # Turn the item into text depending on its kind.
        if label == "table":
            chunk = _table_markdown(item, document)
        elif label == "picture":
            chunk = _figure_text(item, document)
        else:
            chunk = _item_text(item)

        # Only keep non-empty chunks.
        if chunk:
            parts.append(chunk)

    # Emit the final section accumulated after the last heading.
    flush()
    return sections

def _build_docling_converter(do_ocr: bool) -> object:
    pipeline_options = PdfPipelineOptions(
        do_ocr=do_ocr,
        do_table_structure=True,
        generate_picture_images=True,
        table_structure_options=TableStructureOptions(do_cell_matching=False),
    )
    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options),
        }
    )