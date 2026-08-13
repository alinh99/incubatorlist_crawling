import json
import logging
import os
from pathlib import Path
from threading import RLock
import time


class GlobalCheckpoint:
    def __init__(self, base_dir: Path, checkpoint_name: str = "crawl_checkpoint.json"):
        self.lock = RLock()
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.base_dir / checkpoint_name
        self.data = self._load()

    def _default(self):
        return {
            "general": {
                "current_page": 1,
                "crawl_completed": False
            },
            "detailed": {
                "crawled_urls": [],
                "item_status": {}  # url: "extracted" | "skipped" | "failed"
            }
        }

    def _load(self):
        if self.path.exists():
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except Exception as e:
                logging.warning(f"Checkpoint corrupted ({e}) → resetting state.")
        return self._default()

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)

        retries = 5
        for attempt in range(retries):
            try:
                os.replace(tmp, self.path)
                break
            except PermissionError:
                if attempt == retries - 1:
                    with open(self.path, "w", encoding="utf-8") as f:
                        json.dump(self.data, f, indent=2)
                    if os.path.exists(tmp):
                        os.remove(tmp)
                else:
                    time.sleep(0.05)

    # =============================
    # GENERAL CRAWL STATE
    # =============================
    def update_page(self, page_num: int):
        with self.lock:
            self.data["general"]["current_page"] = page_num
            self.save()

    def mark_crawl_completed(self):
        with self.lock:
            self.data["general"]["crawl_completed"] = True
            self.save()

    def is_crawl_completed(self) -> bool:
        return self.data["general"].get("crawl_completed", False)

    # =============================
    # DETAILED EXTRACTION STATE
    # =============================
    def add_extracted_items(self, items: list) -> int:
        """Saves ONLY successfully extracted URL status into checkpoint."""
        added = 0
        with self.lock:
            urls = self.data["detailed"]["crawled_urls"]
            status = self.data["detailed"]["item_status"]

            for item in items:
                url = item.get("url") if isinstance(item, dict) else item
                if url and status.get(url) != "extracted":
                    urls.append(url)
                    status[url] = "extracted"
                    added += 1

            if added > 0:
                self.save()
        return added

    def mark_skipped_item(self, url: str):
        """Records a skipped URL status without counting it in crawled_urls."""
        with self.lock:
            status = self.data["detailed"]["item_status"]
            if url not in status:
                status[url] = "skipped"
                self.save()

    def mark_failed_item(self, url: str):
        """Records a failed URL so it can be retried on rerun."""
        with self.lock:
            status = self.data["detailed"]["item_status"]
            status[url] = "failed"
            self.save()

    def get_processed_urls(self) -> set:
        """Returns set of URLs that were either extracted or skipped."""
        status = self.data["detailed"].get("item_status", {})
        return {url for url, stat in status.items() if stat in ("extracted", "skipped")}

    def get_extracted_urls(self) -> list:
        return list(self.data["detailed"]["crawled_urls"])

    def reset(self):
        with self.lock:
            self.data = self._default()
            self.save()