import logging
from config import LOG_DIR, WEBSITE_NAME

def setup_logger():
    log_file = LOG_DIR / f"{WEBSITE_NAME}.log"

    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    fh = logging.FileHandler(log_file, "w", encoding="utf-8")
    ch = logging.StreamHandler()

    fmt = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    fh.setFormatter(fmt)
    ch.setFormatter(fmt)

    logger.addHandler(fh)
    logger.addHandler(ch)

    return logger