import time
import json
import re
import logging
import threading
from typing import List, Dict, Set, Tuple
from lxml import etree
from curl_cffi import requests

from config import (
    MAIN_URL,
    TOTAL_RETRIES,
    MAX_429_RETRIES,
    BASE_BACKOFF,
    EXCLUDED_EXACT_URLS,
    EXCLUDED_PREFIXES
)

class FeedCrawler:
    """Stage 1: Collects ALL available post links without limiting."""
    def __init__(
        self,
        *,
        max_retries: int = TOTAL_RETRIES,
        timeout: int = 300
    ):
        self.max_retries = max_retries
        self.timeout = timeout
        
        self.seen_keys: Set[str] = set()
        self.lock = threading.Lock()

    def collect_feed_links(self) -> List[Dict]:
        logging.info("[STAGE 1] Collecting all feed/sitemap links (UNLIMITED)...")

        homepage_items: List[Dict] = []
        scroll_done = False

        while not scroll_done:
            items, has_more = self._fetch_scroll_html()
            
            if not items or not has_more:
                scroll_done = True

            with self.lock:
                prev_count = len(homepage_items)
                self._merge(homepage_items, items)
                
                # Stop if no new unique links are added
                if len(homepage_items) == prev_count:
                    scroll_done = True
                
            logging.info(f"Feed Status: Collected {len(homepage_items)} total post links so far")
            
            if scroll_done:
                logging.info("[STAGE 1] Reached end of feed collection.")
                break

        return homepage_items

    def _fetch_scroll_html(self) -> Tuple[List[Dict], bool]:
        url = MAIN_URL + "/sitemap.xml"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        }
        
        retry_429 = 0
        for attempt in range(self.max_retries + 1):
            try:
                resp = requests.get(url, headers=headers, impersonate="chrome120", timeout=self.timeout)
                time.sleep(1)
                
                if resp.status_code == 429:
                    retry_429 += 1
                    if retry_429 > MAX_429_RETRIES: 
                        return [], False
                    time.sleep(BASE_BACKOFF * (2 ** (retry_429 - 1)))
                    continue

                if resp.status_code >= 500:
                    logging.error(f"{resp.status_code} Server Error during feed fetch on {url}")
                    return [], False

                resp.raise_for_status()
                
                raw_str = resp.content.decode('utf-8', errors='ignore')
                clean_bytes = raw_str.replace('\xa0', ' ').encode('utf-8')
                
                parser = etree.XMLParser(recover=True)
                root = etree.fromstring(clean_bytes, parser=parser)
                
                all_urls = [
                    elem.text
                    for elem in root.findall(
                        ".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
                    )
                    if elem.text
                ]
                
                filtered_urls = [
                    url
                    for url in all_urls
                    if url not in EXCLUDED_EXACT_URLS
                    and not url.startswith(EXCLUDED_PREFIXES)
                ]
                items = [{"page_url": url, "fallback_title": "item"} for url in filtered_urls]

                return items, len(items) > 0

            except Exception as e:
                logging.error(f"Error parsing feed XML on {url}: {e}")
                time.sleep(1)

        return [], False

    def _merge(self, url_results: List[Dict], items: List[Dict]):
        for item in items:
            link = item.get("page_url")
            if not link or link in self.seen_keys:
                continue

            self.seen_keys.add(link)
            url_results.append(item)