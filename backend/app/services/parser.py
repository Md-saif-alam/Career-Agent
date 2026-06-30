import io
import docx
from pypdf import PdfReader

async def parse_pdf(file_bytes: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        text = ""
        for page in reader.pages:
            text_extracted = page.extract_text()
            if text_extracted:
                text += text_extracted + "\n"
        return text
    except Exception as e:
        print("PDF parsing error:", str(e))
        raise Exception("Failed to parse PDF resume.")

async def parse_docx(file_bytes: bytes) -> str:
    try:
        doc = docx.Document(io.BytesIO(file_bytes))
        text = "\n".join([paragraph.text for paragraph in doc.paragraphs])
        return text
    except Exception as e:
        print("Docx parsing error:", str(e))
        raise Exception("Failed to parse Word document resume.")

async def parse_resume(file_bytes: bytes, mime_type: str) -> str:
    if mime_type == "application/pdf":
        return await parse_pdf(file_bytes)
    elif mime_type in [
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/msword"
    ]:
        return await parse_docx(file_bytes)
    elif mime_type.startswith("text/"):
        return file_bytes.decode("utf-8", errors="ignore")
    else:
        raise Exception("Unsupported resume format. Please upload PDF, DOCX, or TXT.")
