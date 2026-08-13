from urllib.parse import urlparse
import re

def get_username_from_url(url: str):
    parsed = urlparse(url)
    
    # Get path part (e.g: /username)
    path = parsed.path.strip("/")
    
    # If there is a path, return the first part of the path (keeping the original logic)
    if path:
        return path.split("/")[1] if len(path.split("/")) > 1 else path
    
    # If there is no path (homepage URL), return the domain name (without 'www.' if present)
    return parsed.netloc.replace("www.", "")

def slugify_title(title, max_length=120):
    """
    Truncates long titles while preserving the trailing _{index}.
    Example: "Very long description..._4" -> "Very long des..._4"
    """
    if not title:
        return "file"
    
    # Remove newlines, tabs, and replace slashes with dashes
    clean_title = title.replace("\n", " ").replace("\r", " ").replace("/", "-").replace("\\", "-")
    # Remove extra spaces
    clean_title = " ".join(clean_title.split())
    # 2. Extract the index at the end (e.g., '_1', '_10')
    # This regex looks for an underscore followed by digits at the end of the string
    match = re.search(r'(_\d+)$', clean_title)
    
    index_part = ""
    base_text = clean_title

    if match:
        index_part = match.group(1)       # Contains the index (e.g., "_4")
        base_text = clean_title[:match.start()] # Contains the long description
    
    # 3. Calculate how much space is left for the base text
    # Max length (120) minus the length of the index (e.g., 3 for "_10")
    allowed_length = max_length - len(index_part)
    
    if len(base_text) > allowed_length:
        base_text = base_text[:allowed_length].strip()

    # 4. Re-attach the index to the truncated text
    return f"{base_text}{index_part}"