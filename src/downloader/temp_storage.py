import json
import asyncio
from pathlib import Path

class TempStorage:
    def __init__(self, temp_path: Path):
        self.temp_path = Path(temp_path)
        self.temp_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()

    async def append_item(self, item: dict):
        """Appends a single scraped record to the temp file in a thread-safe manner."""
        async with self._lock:
            with open(self.temp_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")

    def load_all_items(self) -> list:
        """Reads all items appended during the current session."""
        if not self.temp_path.exists():
            return []
        items = []
        with open(self.temp_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        items.append(json.loads(line))
                    except Exception:
                        pass
        return items

    def cleanup(self):
        """Removes the temporary file after export completes."""
        if self.temp_path.exists():
            try:
                self.temp_path.unlink()
            except Exception:
                pass