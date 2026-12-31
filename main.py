"""
The main process for the NFL touchdown bot application.
"""

import argparse
from datetime import datetime, timedelta
import threading
import logging
import signal
import sys

from flask import Flask
from waitress import serve

from src import logger
from src import schedule
from src import bot
from src import health
from src import log_page
from src import status
from src.output.output import output

app = Flask(__name__)

# prevent flask from logging requests
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)

@app.route("/", methods=["GET"])
def home():
    """
    Front-end of the web application.
    """
    return "The NFL touchdown bot is running."

def shutdown(_signum, _frame):
    """
    Shutdown the bot and the web application.
    """
    logger.log.info("Shutting down...")
    sys.exit(0)


health.register_health_route(app)
status.register_status_route(app)
log_page.register_log_route(app)

signal.signal(signal.SIGTERM, shutdown)


if __name__ == '__main__':

    parser = argparse.ArgumentParser(description="NFL touchdown bot")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run without posting to Bluesky/Twitter; log output locally only.",
    )
    parser.add_argument(
        "--yesterday",
        action="store_true",
        help="Process yesterday's games once and exit.",
    )
    parser.add_argument(
        "--date",
        help="Process the games on the given date (YYYY-MM-DD, Eastern) once and exit.",
    )

    args = parser.parse_args()

    if args.dry_run:
        output.dry_run = True
        logger.log.info("Dry run enabled. Using Printer output only.")

    if args.yesterday or args.date:
        if args.yesterday:
            day = schedule.get_current_date() - timedelta(days=1)
        else:
            day = schedule.TIME_ZONE.localize(  # type: ignore[attr-defined]
                datetime.strptime(args.date, schedule.DATE_FORMAT))
        output.set_duplicate_reference_date(day)
        bot.run_for_date(day)
        sys.exit(0)

    # Run the bot in the background
    bot_thread = threading.Thread (target = bot.run, daemon = True)
    bot_thread.start()

    health.start_health_watchdog()

    # Run the front-end web application
    # Slow health checks can each hold a thread, so keep enough of them for the status page.
    serve(app, host="0.0.0.0", port=5000, threads=12, _quiet=True)
