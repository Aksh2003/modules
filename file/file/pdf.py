import PyPDF2
import pikepdf
from io import BytesIO

def convert_pdf_to_text(self, file: bytes) -> str:
   text = ""
   try:
      pdf_reader = PyPDF2.PdfReader(BytesIO(file))
      for page in pdf_reader.pages:
            text += page.extract_text()
   except PyPDF2.errors.PdfReadError as e:
      with pikepdf.open(file) as pdf:
            for page in pdf.pages:
               text += page.get_text()
   return text