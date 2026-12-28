"""
Runs dbt with Redshift credentials fetched at runtime from Secrets Manager.

Why a wrapper?  dbt's profiles.yml can only read environment variables, not AWS
Secrets Manager. This script fetches the Redshift password (the secret Terraform
told Redshift to manage), puts it into environment variables for the dbt process
only, then runs dbt. No password ever sits in a file.

Usage:
    python -m cdebite.transform.run_dbt                  # dbt build (run + test)
    python -m cdebite.transform.run_dbt run --select staging
    python -m cdebite.transform.run_dbt source freshness

Docs: https://docs.getdbt.com/reference/dbt-jinja-functions/env_var
"""

import json
import logging
import os
import subprocess
import sys
from pathlib import Path

from cdebite.config.settings import load_settings
from cdebite.utils.aws import target_session
from cdebite.utils.logger import setup_logging

logger = logging.getLogger(__name__)


def dbt_env(settings) -> dict:
    if not (settings.redshift_host and settings.redshift_secret_arn and settings.redshift_database):
        raise RuntimeError("REDSHIFT_HOST, REDSHIFT_DATABASE and REDSHIFT_SECRET_ARN must be set")
    sm = target_session(settings).client("secretsmanager")
    secret = json.loads(sm.get_secret_value(SecretId=settings.redshift_secret_arn)["SecretString"])
    env = os.environ.copy()
    env.update({
        "DBT_REDSHIFT_HOST": settings.redshift_host,
        "DBT_REDSHIFT_PORT": str(settings.redshift_port),
        "DBT_REDSHIFT_DATABASE": settings.redshift_database,
        "DBT_REDSHIFT_USER": secret["username"],
        "DBT_REDSHIFT_PASSWORD": secret["password"],
        "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
    })
    return env


def main() -> int:
    settings = load_settings()
    setup_logging(settings.log_level)
    project_dir = Path(os.getenv("DBT_PROJECT_DIR", "dbt")).resolve()
    args = sys.argv[1:] or ["build"]
    # Use the dbt installed next to this Python (the pipeline venv in Docker), else PATH.
    local_dbt = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")
    dbt_bin = str(local_dbt) if local_dbt.exists() else "dbt"
    cmd = [dbt_bin, *args, "--project-dir", str(project_dir), "--profiles-dir", str(project_dir)]
    try:
        env = dbt_env(settings)
    except Exception:
        logger.exception("Could not prepare dbt credentials")
        return 1
    logger.info("Running: %s", " ".join(cmd))
    return subprocess.run(cmd, env=env).returncode  # dbt's own exit code: 0 = success


if __name__ == "__main__":
    sys.exit(main())
