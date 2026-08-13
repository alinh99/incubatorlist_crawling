import argparse
import asyncio
import logging
from pathlib import Path

from crawler.feed_crawler import FeedCrawler
from crawler.detail_crawler import AsyncDetailCrawler
from downloader.export import export_data
from downloader.temp_storage import TempStorage
from pipeline.checkpoint import GlobalCheckpoint

from utils.helpers import slugify_title
from utils.logger import setup_logger

from config import BASE_DIR, OUTPUT_DIR, CHECKPOINT_DIR, MAX_WORKERS, TOTAL_LIMITED_URLS


# =====================================================
# ARGUMENTS
# =====================================================

def parse_args():
    parser = argparse.ArgumentParser("IncubatorList Data Scraper")

    parser.add_argument(
        "--output-dir", 
        type=str, 
        default=str(Path(BASE_DIR) / OUTPUT_DIR), 
        help="Directory to save exports"
    )
    parser.add_argument(
        "--output-file-name", 
        type=str, 
        default="crawled_dataset", 
        help="Filename to save exports"
    )
    parser.add_argument(
        "--checkpoint-dir", 
        type=str, 
        default=str(Path(BASE_DIR) / CHECKPOINT_DIR), 
        help="Directory for checkpoint file"
    )

    parser.add_argument(
        "--limit-urls", 
        type=int, 
        default=TOTAL_LIMITED_URLS,
        help="Maximum total valid extracted items to limit in Stage 2. Pass -1 or 0 for unlimited."
    )
    parser.add_argument(
        "--workers-crawl", 
        type=int, 
        default=MAX_WORKERS, 
        help="Concurrency limit for detail page crawling"
    )

    parser.add_argument(
        "--disable-checkpoint", 
        action="store_true", 
        default=False, 
        help="Disable reading/writing checkpoints"
    )
    parser.add_argument(
        "--reset",
        type=str,
        choices=["all", "crawl"],
        help="Reset checkpoint state before execution",
        default=None
    )

    args = parser.parse_args()
    
    if args.limit_urls is not None and args.limit_urls <= 0:
        args.limit_urls = None

    return args


# =====================================================
# RESET LOGIC
# =====================================================

def handle_reset(args, checkpoint: GlobalCheckpoint):
    if not args.reset or args.disable_checkpoint:
        return

    logging.info(f"🔄 Executing reset option: {args.reset}")
    if args.reset == "all":
        checkpoint.reset()
    elif args.reset == "crawl":
        checkpoint.data["general"]["crawl_completed"] = False
        checkpoint.save()
    
    logging.info("✔ Reset successful.")


# =====================================================
# CRAWLING & EXPORT PROCESS
# =====================================================

def run_crawler(args):
    checkpoint_dir = Path(args.checkpoint_dir)
    output_dir = Path(args.output_dir)

    # Temporary storage file for the current crawling batch
    temp_storage = TempStorage(output_dir / "temp_crawled_batch.jsonl")

    # 1. Initialize Checkpoint System
    ckpt = None if args.disable_checkpoint else GlobalCheckpoint(checkpoint_dir)
    if ckpt:
        handle_reset(args, ckpt)

    # =====================================================
    # STAGE 1: UNLIMITED FEED / LISTING CRAWL
    # =====================================================
    logging.info("🔵 Stage 1: Collecting ALL feed links...")
    
    feed_crawler = FeedCrawler(
        max_retries=10,
        timeout=300
    )
    feed_items = feed_crawler.collect_feed_links()

    if ckpt:
        ckpt.mark_crawl_completed()
        logging.info("✔ Marked general feed crawl phase as completed.")

    logging.info(f"Retrieved {len(feed_items)} feed items total.")

    # =====================================================
    # STAGE 2: DETAILED PAGE CRAWL (ASYNC)
    # =====================================================
    limit_display = args.limit_urls if args.limit_urls is not None else "UNLIMITED (ALL)"
    logging.info(
        f"🔵 Stage 2: Scraping detailed metadata with valid item limit '{limit_display}' "
        f"using concurrency limit {args.workers_crawl}..."
    )
    
    detail_crawler = AsyncDetailCrawler(
        checkpoint=ckpt,
        temp_storage=temp_storage,  # Streams freshly crawled items directly to temp disk
        total_limited_urls=args.limit_urls,
        max_retries=5,
        timeout=300,
        concurrency_limit=args.workers_crawl
    )

    # Execute async crawling loop
    asyncio.run(detail_crawler.scrape_details(feed_items))

    # =====================================================
    # STAGE 3: EXPORT & MERGE
    # =====================================================
    new_records = temp_storage.load_all_items()

    for record in new_records:
        if "title" in record:
            record["title"] = slugify_title(record["title"])

    logging.info(f"Exporting newly scraped {len(new_records)} items to {output_dir}...")
    
    export_data(
        new_data=new_records,
        output_dir=output_dir,
        filename=args.output_file_name,
        formats=["json", "csv", "parquet"]
    )

    # Clean up temporary streaming file
    temp_storage.cleanup()
    logging.info("✅ Pipeline finished successfully.")


# =====================================================
# MAIN
# =====================================================

def main():
    args = parse_args()
    setup_logger()

    try:
        run_crawler(args)
    except Exception as e:
        logging.exception(f"❌ Fatal execution error: {e}")


if __name__ == "__main__":
    main()