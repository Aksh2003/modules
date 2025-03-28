import openpyxl
from io import BytesIO

def retrieve_texts(file: bytes) -> list[str]:
   texts = []
   workbook = openpyxl.load_workbook(BytesIO(file))
   for sheet_name in workbook.sheetnames:
      text = ""
      sheet = workbook[sheet_name]
      for row in sheet.iter_rows():
            for cell in row:
               text += f"{str(cell.value)} " if cell.value is not None else " "
            text += "\n"
      texts.append(text)
   return texts