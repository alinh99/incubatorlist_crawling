from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
OUTPUT_DIR = BASE_DIR / "raw"
LOG_DIR = BASE_DIR / "logs"
CHECKPOINT_DIR = BASE_DIR / "checkpoints"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)

SCROLL_RETRIES = 10
TOTAL_LIMITED_URLS = 2000

MAX_WORKERS = 5
TOTAL_RETRIES = 10
ENABLE_CHECKPOINT = True
MAX_DURATION = 180  # in seconds

MAIN_URL = "https://incubatorlist.com" # incubatorlist.com URL
WEBSITE_NAME = "incubatorlist" # Name of Log file
TOTAL_RETRIES = 10 # number of retries to get urls
MAX_WORKER = 5 # multithreading (2–6 based on your RAM)
MAX_429_RETRIES = 100
BASE_BACKOFF = 5  # seconds

EXCLUDED_EXACT_URLS = {
    MAIN_URL,
    f"{MAIN_URL}",
    f"{MAIN_URL}/pricing",
    f"{MAIN_URL}/for-programs",
    f"{MAIN_URL}/newsletter",
    f"{MAIN_URL}/resources",
}

EXCLUDED_PREFIXES = (f"{MAIN_URL}/resources/",)