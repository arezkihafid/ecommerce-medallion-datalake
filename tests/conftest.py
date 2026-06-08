import os
import sys

import pytest
from pyspark.sql import SparkSession

# Permet `from jobs.silver_transform import ...` (jobs/ comme package) tout en
# laissant les jobs eux-mêmes faire `from common import ...` (jobs/ sur le path).
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_JOBS_DIR = os.path.join(_PROJECT_ROOT, "jobs")
for _path in (_PROJECT_ROOT, _JOBS_DIR):
    if _path not in sys.path:
        sys.path.insert(0, _path)


@pytest.fixture(scope="session")
def spark():
    session = (
        SparkSession.builder.appName("datalake-tests")
        .master("local[1]")
        .config("spark.sql.shuffle.partitions", "1")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    yield session
    session.stop()
