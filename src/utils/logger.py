"""
One logging setup for the whole project. Call setup_logging() ONCE at an entry
point (a main() function). Every module then does:

    import logging
    logger = logging.getLogger(__name__)

Docs: https://docs.python.org/3/howto/logging.html
"""

import logging
import sys

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=level.upper(),
        format=LOG_FORMAT,
        stream=sys.stdout,  # console: Docker and Airflow collect stdout
        force=True,
    )
    # AWS / HTTP libraries are very chatty at DEBUG; keep them quiet.
    for noisy in ("boto3", "botocore", "urllib3", "s3transfer"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
