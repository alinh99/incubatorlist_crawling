import asyncio
import logging
import re
from typing import List, Dict, Optional
from selectolax.parser import HTMLParser
from curl_cffi.requests import AsyncSession

from config import MAIN_URL, TOTAL_RETRIES, MAX_WORKERS, TOTAL_LIMITED_URLS
from utils.parsers import extract_full_number_payload, safe_join


class AsyncDetailCrawler:
    """Stage 2: Scrapes detailed page metadata asynchronously."""

    def __init__(
        self,
        *,
        checkpoint=None,
        temp_storage=None,  # Pass TempStorage instance
        total_limited_urls: Optional[int] = TOTAL_LIMITED_URLS,
        max_retries: int = TOTAL_RETRIES,
        timeout: int = 300,
        concurrency_limit: int = MAX_WORKERS,
    ):
        self.checkpoint = checkpoint
        self.temp_storage = temp_storage
        self.max_retries = max_retries
        self.timeout = timeout
        self.concurrency_limit = concurrency_limit
        self.total_limited_urls = total_limited_urls
        self.extracted_count = 0
        self.semaphore = asyncio.Semaphore(concurrency_limit)
        self.checkpoint_lock = asyncio.Lock()

    def _has_reached_limit(self) -> bool:
        if self.total_limited_urls is None:
            return False
        return self.extracted_count >= self.total_limited_urls

    def _should_skip_url(self, page_url: str) -> bool:
        if page_url.startswith(f"{MAIN_URL}/best-") or page_url.startswith(f"{MAIN_URL}/top-"):
            logging.warning(f"Skipping url: {page_url} due to static route pattern")
            return True
        return False

    def _should_skip_response(self, resp_text: str, tree: HTMLParser, fallback_title: str, page_url: str) -> bool:
        resp_text_lower = resp_text.lower()
        if "no programs found matching your filters" in resp_text_lower:
            logging.warning("Skipping url due to 'No programs found' message")
            return True

        if "investor profile" in resp_text_lower:
            logging.warning(f"Skipping url due to 'Investor Profile' message - url: {page_url}")
            return True

        page_title_elem = tree.css_first("title")
        title = page_title_elem.text().strip() if page_title_elem else fallback_title
        if re.search(r"^Top\b.*\|\s*IncubatorList$", title, re.IGNORECASE):
            logging.warning(f"Skipping url due to title regex match: '{title}' - url: {page_url}")
            return True

        return False

    def _map_payload_to_dict(self, page_url: str, fallback_title: str, payload: Dict, tree: HTMLParser) -> Dict:
        program_obj = payload.get("program") or {}
        demand_stats = payload.get("demandStats") or {}

        logo_url = str(program_obj.get("logoUrl", ""))
        if not logo_url:
            img_elem = tree.css_first("img")
            if img_elem and img_elem.attributes.get("src"):
                src = img_elem.attributes.get("src")
                logo_url = src if MAIN_URL in src else f"{MAIN_URL}{src}"

        return {
            "url": page_url,
            "visit_website_url": str(program_obj.get("link", "")),
            "contact_program_url": str(program_obj.get("programEmail", "")),
            "apply_now_url": str(program_obj.get("applicationUrl", "")),
            "title": program_obj.get("name") or fallback_title,
            "description": str(program_obj.get("description", "")),
            "logo_url": logo_url,
            "categories": safe_join(program_obj.get("categories", []), ","),
            "prefered_stages": safe_join(program_obj.get("fundingType", []), ","),
            "updated_date": str(program_obj.get("lastUpdated", "")),
            "founded": program_obj.get("foundedDate", 0),
            "application_deadline": str(program_obj.get("applicationDeadline", "")),
            "city": safe_join(program_obj.get("city", []), ", "),
            "country": safe_join(program_obj.get("country", []), ", "),
            "application_status": str(program_obj.get("applicationStatus", "Closed")),
            "profile_view_30d": demand_stats.get("views30d", 0),
            "diversity": safe_join(program_obj.get("diversity", []), ", "),
            "is_reported": "Yes" if program_obj.get("isReported") is True else "No",
            "entity_type": str(program_obj.get("entityType", "")),
            "team_member_urls": safe_join(program_obj.get("teamMemberUrls", []), ", "),
            "partner_at": safe_join(program_obj.get("partnerAt", []), ", "),
            "program_types": safe_join(program_obj.get("programType", []), ", "),
            "region": safe_join(program_obj.get("region", []), ", "),
            "worked_at": safe_join(program_obj.get("workedAt", []), ", "),
            "is_published": "Yes" if program_obj.get("published") is True else "No",
            "countries_invested": safe_join(program_obj.get("countriesInvested", []), ", "),
            "link_checked_at": str(program_obj.get("linkCheckedAt", "")),
            "link_status": str(program_obj.get("linkStatus", "")),
            "prominence_score": program_obj.get("prominenceScore", 0),
            "data_refresh_confidence": str(program_obj.get("dataRefreshConfidence", "")),
            "data_refresh_mode": str(program_obj.get("dataRefreshMode", "")),
            "data_refresh_source_url": str(program_obj.get("dataRefreshSourceUrl", "")),
            "data_refreshed_at": str(program_obj.get("dataRefreshedAt", "")),
            "deadline_note": str(program_obj.get("deadlineNote", "")),
            "deadline_source": str(program_obj.get("deadlineSource", "")),
            "pipeline_last_run_at": str(program_obj.get("pipelineLastRunAt", "")),
            "pipeline_phase": str(program_obj.get("pipelinePhase", "")),
            "pipeline_refreshed_at": str(program_obj.get("pipelineRefreshedAt", "")),
            "created_at": str(program_obj.get("createdAt", "")),
            "favourites": demand_stats.get("favourites", 0),
            "duration": str(program_obj.get("duration", "")),
            "number_of_investments": program_obj.get("numberOfInvestments", 0),
            "offer_details": program_obj.get("offerDetails", 0),
            "program_fee": program_obj.get("programFee", 0),
            "is_remote": "Yes" if program_obj.get("remote") is True else "No",
            "sologan": str(program_obj.get("sologan", "")),
            "number_of_alumni_startups": program_obj.get("numberOfAlumniStartups", 0),
            "offer": program_obj.get("offer", 0),
            "source": "detail_page",
        }

    async def _fetch_page_detail(self, session: AsyncSession, page_url: str, fallback_title: str) -> Optional[Dict]:
        async with self.semaphore:
            if self._has_reached_limit():
                return None

            if self._should_skip_url(page_url):
                if self.checkpoint:
                    async with self.checkpoint_lock:
                        self.checkpoint.mark_skipped_item(page_url)
                return None

            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            }

            for attempt in range(self.max_retries + 1):
                try:
                    resp = await session.get(page_url, headers=headers, impersonate="chrome120", timeout=self.timeout)
                    resp.raise_for_status()

                    tree = HTMLParser(resp.text)
                    if self._should_skip_response(resp.text, tree, fallback_title, page_url):
                        if self.checkpoint:
                            async with self.checkpoint_lock:
                                self.checkpoint.mark_skipped_item(page_url)
                        return None

                    if self._has_reached_limit():
                        return None
                    self.extracted_count += 1

                    payload_dicts = extract_full_number_payload(tree)
                    if not payload_dicts:
                        logging.warning(f"No payload data extracted from URL {page_url}")
                        if self.checkpoint:
                            async with self.checkpoint_lock:
                                self.checkpoint.mark_skipped_item(page_url)
                        return None

                    payload = payload_dicts[0] if isinstance(payload_dicts[0], dict) else {}
                    record = self._map_payload_to_dict(page_url, fallback_title, payload, tree)

                    # Append to temporary file immediately
                    if self.temp_storage and record:
                        await self.temp_storage.append_item(record)

                    return record

                except Exception as e:
                    logging.warning(f"Failed to parse detail page {page_url} (Attempt {attempt+1}): {e}")
                    await asyncio.sleep(1)

            if self.checkpoint:
                async with self.checkpoint_lock:
                    self.checkpoint.mark_failed_item(page_url)
            return None

    async def scrape_details(self, items: List[Dict]) -> List[Dict]:
        if self.checkpoint:
            processed_urls = self.checkpoint.get_processed_urls()
            items = [item for item in items if item["page_url"] not in processed_urls]
            logging.info(f"[STAGE 2] Resuming execution. {len(processed_urls)} items skipped from checkpoint.")

        logging.info(f"[STAGE 2] Scraping detail data for {len(items)} remaining items using async concurrency...")
        results = []

        async with AsyncSession() as session:
            tasks = [
                self._fetch_page_detail(session, item["page_url"], item["fallback_title"])
                for item in items
            ]
            
            for future in asyncio.as_completed(tasks):
                data = await future
                if data:
                    results.append(data)
                    if self.checkpoint:
                        async with self.checkpoint_lock:
                            self.checkpoint.add_extracted_items([data])
                    logging.info(f"[DETAIL] Parsed ({len(results)}/{self.total_limited_urls or len(items)}): {data.get('title')}")

        return results