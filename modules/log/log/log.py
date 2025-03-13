def retrieve_texts(file: bytes) -> list[str]:
   text = file.decode("utf-8")
   return [text]