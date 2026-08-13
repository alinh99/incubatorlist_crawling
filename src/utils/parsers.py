import re, json, logging
from typing import List, Dict, Any
from selectolax.parser import HTMLParser

def extract_full_number_payload(tree: HTMLParser) -> List[Dict[str, Any]]:
    """
    Extracts Next.js RSC payload chunks and cleanly parses the JSON objects
    containing both 'program' data and 'demandStats'.
    """
    extracted_data = []

    for script in tree.css("script"):
        text = script.text()
        if not text or "self.__next_f.push" not in text:
            continue

        matches = re.findall(
            r'self\.__next_f\.push\(\s*\[\s*\d+\s*,\s*"(\d+:.*?)"\s*\]\s*\)',
            text,
            re.DOTALL,
        )
        
        for raw_chunk in matches:
            try:
                json_str = f'"{raw_chunk}"'.replace("\n", "\\n")
                unescaped_chunk = json.loads(json_str)
            except json.JSONDecodeError:
                unescaped_chunk = (
                    raw_chunk.replace(r'\"', '"')
                    .replace(r"\\", "\\")
                    .replace(r"\n", "\n")
                )

            payload_match = re.search(
                r'(\{"program"\s*:\s*\{.*?\},\s*"demandStats"\s*:\s*\{.*?\}\})',
                unescaped_chunk,
                re.DOTALL,
            )

            if not payload_match:
                payload_match = re.search(
                    r'(\{"program"\s*:\s*\{.*?\})', unescaped_chunk, re.DOTALL
                )
            
            if not payload_match:
                payload_match = re.search(
                    r'(\{"metadata"\s*:\s*\[.*?\]\})', 
                    unescaped_chunk, 
                    re.DOTALL
                )

            if not payload_match:
                continue

            dict_str = payload_match.group(1)
            clean_dict_str = re.sub(r'"\$D([^"]+)"', r'"\1"', dict_str)

            try:
                parsed_json = json.loads(clean_dict_str)
                if isinstance(parsed_json, dict) and ("program" in parsed_json or "demandStats" in parsed_json):
                    extracted_data.append(parsed_json)
            except json.JSONDecodeError as e:
                logging.warning(f"Failed to decode payload JSON: {e}")

    return extracted_data

def safe_join(val, sep=", "):
    if isinstance(val, list):
        return sep.join(str(item) for item in val if item)
    return str(val) if val is not None else ""