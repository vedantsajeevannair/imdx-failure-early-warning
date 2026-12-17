import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(scope="session")
def client():
    from api.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture
def job():
    return {
        "job_id": "job_test_1", "tenant_id": "tenant_010", "file_type": "zip", "size_mb": 2500.0,
        "protocol": "sftp", "source": "api", "region": "eu-west-1",
        "job_start_ts": "2026-07-06 03:15:00", "hour_of_day": 3, "day_of_week": 0,
        "concurrent_jobs": 18, "queue_depth": 120, "dest_latency_ms": 300,
        "chunk_size_mb": 16, "quota_warning": 1,
    }
