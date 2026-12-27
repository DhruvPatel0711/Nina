"""Which files Nina reads. Decided by what is in the file: its name and the type a browser sends can say anything."""
import io
import zipfile

PDF, PNG, JPEG = "application/pdf", "image/png", "image/jpeg"
OFFICE = "application/vnd.openxmlformats-officedocument."
WORD, EXCEL, SLIDES = OFFICE + "wordprocessingml.document", OFFICE + "spreadsheetml.sheet", OFFICE + "presentationml.presentation"
IMAGES = (PNG, JPEG)
SUFFIX = {PDF: ".pdf", PNG: ".png", JPEG: ".jpg", WORD: ".docx", EXCEL: ".xlsx", SLIDES: ".pptx"}
UNPACKED = 500_000_000  # Bytes. A small zip can unpack to fill the memory.


class Unreadable(ValueError):
    pass


def media_type(body: bytes) -> str:
    if b"%PDF-" in body[:1024]:
        return PDF
    if body.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if body.startswith(b"\xff\xd8\xff"):
        return JPEG
    if body.startswith(b"\xd0\xcf\x11\xe0"):
        raise Unreadable("this is an old or password-protected Office file; save it as .docx, .xlsx or .pptx without a password")
    if body.startswith(b"PK"):
        try:
            with zipfile.ZipFile(io.BytesIO(body)) as z:
                parts = {i.filename for i in z.infolist()}
                size = sum(i.file_size for i in z.infolist())
        except zipfile.BadZipFile:
            raise Unreadable("the file is damaged") from None
        for part, kind in (("word/document.xml", WORD), ("xl/workbook.xml", EXCEL), ("ppt/presentation.xml", SLIDES)):
            if part in parts:
                if size > UNPACKED:
                    raise Unreadable("the file unpacks to more than 500 MB")
                return kind
    raise Unreadable("the file is not a PDF, a Word, Excel or PowerPoint file, or a PNG or JPEG image")
