import docx as docs
from io import BytesIO

def retrieve_texts(file: bytes) -> list[str]:
   text = ""
   doc = docs.Document(BytesIO(file))
   for paragraph in doc.paragraphs:
      text += paragraph.text
   return [text]