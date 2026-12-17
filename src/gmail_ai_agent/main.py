"""Entry point for the portfolio auto-reply agent.

Place this file at: src/gmail_ai_agent/main.py

Run from the project root:

    python -m gmail_ai_agent.main            # keep polling
    python -m gmail_ai_agent.main --once     # check the inbox once and exit

Safe by default: DRY_RUN is on unless you set DRY_RUN=false in .env.
"""

from __future__ import annotations

import argparse
import logging
import time
from logging.handlers import RotatingFileHandler

from dotenv import load_dotenv

from gmail_ai_agent.gmail.auth import get_gmail_service
from gmail_ai_agent.portfolio.handler import Processor, Settings
from gmail_ai_agent.storage.db import BASE_DIR, Database

logger = logging.getLogger("gmail_ai_agent")


def _setup_logging() -> None:
    log_dir = BASE_DIR / "data"
    log_dir.mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    file = RotatingFileHandler(
        log_dir / "agent.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file.setFormatter(fmt)

    logging.basicConfig(level=logging.INFO, handlers=[console, file])


def main() -> None:
    parser = argparse.ArgumentParser(description="Portfolio Gmail auto-reply agent")
    parser.add_argument("--once", action="store_true", help="check the inbox once and exit")
    args = parser.parse_args()

    load_dotenv(BASE_DIR / ".env")
    _setup_logging()
    settings = Settings.from_env()

    service = get_gmail_service()
    own_address = service.users().getProfile(userId="me").execute()["emailAddress"]

    mode = "DRY RUN (nothing is sent)" if settings.dry_run else "LIVE (replies are sent)"
    logger.info("Started as %s | mode: %s", own_address, mode)

    with Database() as db:
        processor = Processor(service, db, own_address, settings)
        try:
            while True:
                try:
                    counts = processor.run_once()
                    if counts:
                        logger.info("Poll finished: %s", counts)
                except Exception:
                    # Network blip, expired token, etc. Log it and keep running.
                    logger.exception("Poll failed")
                if args.once:
                    break
                time.sleep(settings.poll_seconds)
        except KeyboardInterrupt:
            logger.info("Stopped.")


if __name__ == "__main__":
    main()
