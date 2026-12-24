_HEADINGS = {"title", "section_header"}
_SKIPPED = {"page_header", "page_footer"}
_ACCEPTED_STATUS = {"success", "paritaily_success"}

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
    return str[value].strip().lower()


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
    