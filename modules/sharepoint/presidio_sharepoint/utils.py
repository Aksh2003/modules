import re
from urllib.parse import urlparse, parse_qs, unquote
from bs4 import BeautifulSoup

def clean_text_for_indexing(raw_text):
    """
    Clean and normalize raw text for search indexing.

    Args:
        raw_text (str): The raw text to be cleaned

    Returns:
        str: The cleaned text
    """
    text = raw_text.replace('\t', ' ')
    text = text.replace('\f', '')
    text = re.sub(r'\n{2,}', '\n\n', text)
    return text.strip()

def is_document_url(url):
    """
    Check if URL points to a document or viewer-style link to a document.

    Args:
        url (str): The URL to check

    Returns:
        bool: True if the URL points to a document, False otherwise
    """
    document_extensions = [
        '.docx', '.xlsx', '.pptx', '.pdf', '.txt', '.csv', 
        '.json', '.xml', '.md', '.js', '.css', '.html'
    ]
    
    parsed_url = urlparse(url)
    path = parsed_url.path.lower()

    for ext in document_extensions:
        if path.endswith(ext):
            return True

    query = parse_qs(parsed_url.query)
    if 'id' in query:
        decoded_id = unquote(query['id'][0])
        for ext in document_extensions:
            if decoded_id.lower().endswith(ext):
                return True

    return False

def extract_path(url):
    """
    Extract the path or ID from a URL.

    Args:
        url (str): The URL to extract from

    Returns:
        str: The extracted path or ID
    """
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    if 'id' in query:
        return unquote(query['id'][0])
    return parsed.path

def extract_webpart_content(webpart, extracted_text):
    """
    Helper method to extract content from a single webpart.
    
    Args:
        webpart (dict): The webpart JSON object
        extracted_text (list): The list to append extracted text to 

    Returns:
        None
    """
    html = webpart.get("innerHtml", "")
    if html:
        soup = BeautifulSoup(html, "html.parser")
        text = soup.get_text(separator=" ", strip=True)
        if text:
            extracted_text.append(text)
    
    data_section = webpart.get("data", {})
    
    title = data_section.get("title", "")
    if title:
        extracted_text.append(f"Title: {title}")
        
    description = data_section.get("description", "")
    if description:
        extracted_text.append(f"Description: {description}")
    
    properties = data_section.get("properties", {})
    if properties:
        persons = properties.get("persons", [])
        for person in persons:
            person_data = []
            for key, value in person.items():
                if value and key not in ["@odata.type"]:
                    person_data.append(f"{key}: {value}")
            
            if person_data:
                extracted_text.append(" | ".join(person_data))
    
    server_content = data_section.get("serverProcessedContent", {})
    if server_content:
        text_items = server_content.get("text", {})
        for key, value in text_items.items():
            if value:
                extracted_text.append(value)
        
        plain_texts = server_content.get("searchablePlainTexts", [])
        for item in plain_texts:
            key = item.get("key", "")
            value = item.get("value", "")
            
            if value:
                # Check if it's a persons array item
                if "persons[" in key and "].name" in key:
                    extracted_text.append(f"Name: {value}")
                elif "persons[" in key and "].email" in key:
                    extracted_text.append(f"Email: {value}")
                elif "title" in key:
                    extracted_text.append(f"Title: {value}")
                else:
                    extracted_text.append(value)
        
        html_strings = server_content.get("htmlStrings", {})
        if isinstance(html_strings, dict):
            for key, html_fragment in html_strings.items():
                soup = BeautifulSoup(html_fragment, "html.parser")
                html_text = soup.get_text(separator=" ", strip=True)
                if html_text:
                    extracted_text.append(html_text)
        elif isinstance(html_strings, list):
            for html_fragment in html_strings:
                if isinstance(html_fragment, dict) and "value" in html_fragment:
                    html_fragment = html_fragment["value"]
                
                if html_fragment and isinstance(html_fragment, str):
                    soup = BeautifulSoup(html_fragment, "html.parser")
                    html_text = soup.get_text(separator=" ", strip=True)
                    if html_text:
                        extracted_text.append(html_text)