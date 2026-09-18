from bs4 import BeautifulSoup
import re

def convert_html_to_markdown(html_content: str) -> str:
    """
    Quick and dirty HTML to Markdown converter to allow the Risk Analyzer 
    to process HTML output from DocScanner's PDF/ZIP extractors.
    """
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Replace headings
    for i in range(1, 7):
        for h in soup.find_all(f'h{i}'):
            h.insert_before(f"\n\n{'#' * i} {h.get_text().strip()}\n\n")
            h.unwrap()
            
    # Replace images
    for img in soup.find_all('img'):
        alt = img.get('alt', '')
        src = img.get('src', '')
        img.insert_before(f"![{alt}]({src})")
        img.unwrap()
        
    # Replace links
    for a in soup.find_all('a'):
        href = a.get('href', '')
        text = a.get_text()
        a.insert_before(f"[{text}]({href})")
        a.unwrap()
        
    # Replace code blocks
    for pre in soup.find_all('pre'):
        code = pre.find('code')
        text = code.get_text() if code else pre.get_text()
        pre.insert_before(f"\n```\n{text}\n```\n")
        pre.unwrap()
        
    # Replace inline code
    for code in soup.find_all('code'):
        code.insert_before(f"`{code.get_text()}`")
        code.unwrap()
        
    # Replace ordered lists (steps)
    for ol in soup.find_all('ol'):
        for i, li in enumerate(ol.find_all('li', recursive=False)):
            text = li.get_text(separator='\n').strip()
            li.insert_before(f"\n{i+1}. {text}")
            li.unwrap()
        ol.unwrap()

    # Replace unordered lists
    for ul in soup.find_all('ul'):
        for li in ul.find_all('li', recursive=False):
            text = li.get_text(separator='\n').strip()
            li.insert_before(f"\n* {text}")
            li.unwrap()
        ul.unwrap()
        
    # Paragraphs
    for p in soup.find_all('p'):
        text = p.get_text(separator='\n').strip()
        p.insert_before(f"\n\n{text}\n\n")
        p.unwrap()
        
    # Get remaining text
    text = soup.get_text(separator='\n')
    
    # Clean up excessive newlines
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()
