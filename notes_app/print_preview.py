"""Rasterize a single page of an internally generated, validated PDF."""
from .document_export import ExportError, MAX_PAGES

MAX_PREVIEW_EDGE = 1600
MAX_PREVIEW_BYTES = 4 * 1024 * 1024


def valid_preview_page(value):
    return type(value) is int and 1 <= value <= MAX_PAGES


def preview_page(pdf_bytes, page_number):
    """Do not store PDFs or images; cap work and return one page and total."""
    import fitz
    if not valid_preview_page(page_number):
        raise ExportError("Invalid print preview page.")
    with fitz.open(stream=pdf_bytes, filetype="pdf") as pdf:
        if not 1 <= len(pdf) <= MAX_PAGES or page_number > len(pdf):
            raise ExportError("Print preview page is outside the document.")
        page = pdf[page_number - 1]
        scale = min(1.75, (MAX_PREVIEW_EDGE - 1) / max(page.rect.width, page.rect.height))
        raster = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB, alpha=False)
        if max(raster.width, raster.height) > MAX_PREVIEW_EDGE:
            raise ExportError("Print preview page is too large.")
        data = raster.tobytes("png")
        if len(data) > MAX_PREVIEW_BYTES:
            raise ExportError("Print preview image exceeds 4 MiB.")
        return data, len(pdf)
