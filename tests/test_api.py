import time


def test_health(client):
    body = client.get("/health").json()
    assert body["model_loaded"] is True and body["model_version"]


def test_predict_shape(client, job):
    r = client.post("/predict", json=job)
    assert r.status_code == 200
    body = r.json()
    assert set(body) >= {"p_fail", "decision", "reasons", "model_version"}
    assert 0 <= body["p_fail"] <= 1
    assert body["decision"] in (1, 0, -1)
    model_reasons = [x for x in body["reasons"] if x["feature"] != "input_check"]
    assert len(model_reasons) == 3


def test_risky_job_scores_higher_than_quiet_job(client, job):
    quiet = {**job, "job_id": "q", "size_mb": 20.0, "protocol": "https", "concurrent_jobs": 3,
             "queue_depth": 20, "quota_warning": 0, "file_type": "csv",
             "job_start_ts": "2026-07-06 13:15:00", "hour_of_day": 13}
    risky = client.post("/predict", json=job).json()["p_fail"]
    calm = client.post("/predict", json=quiet).json()["p_fail"]
    assert risky > calm


def test_bad_input_gets_422(client, job):
    assert client.post("/predict", json={**job, "size_mb": "big"}).status_code == 422
    assert client.post("/predict", json={**job, "size_mb": -5}).status_code == 422
    assert client.post("/predict", json={**job, "quota_warning": 3}).status_code == 422
    assert client.post("/predict", json={k: v for k, v in job.items() if k != "region"}).status_code == 422
    assert client.post("/predict", json={**job, "hour_of_day": 9}).status_code == 422  # does not match timestamp


def test_leaky_column_rejected(client, job):
    assert client.post("/predict", json={**job, "retry_count": 2}).status_code == 422


def test_unseen_inputs_go_to_review(client, job):
    for change in [{"tenant_id": "tenant_999"}, {"protocol": "ftp"}, {"size_mb": 90000.0}]:
        body = client.post("/predict", json={**job, **change}).json()
        assert body["decision"] == -1, change
        assert body["reasons"][0]["feature"] == "input_check"


def test_batch_1000_under_2_seconds(client, job):
    jobs = [{**job, "job_id": f"j{i}", "size_mb": 10.0 + i} for i in range(1000)]
    client.post("/predict/batch", json={"jobs": jobs[:10]})  # warm-up
    t0 = time.perf_counter()
    r = client.post("/predict/batch", json={"jobs": jobs})
    elapsed = time.perf_counter() - t0
    assert r.status_code == 200 and r.json()["count"] == 1000
    assert elapsed < 2.0, f"took {elapsed:.2f}s"


def test_batch_rejects_bad_row(client, job):
    assert client.post("/predict/batch", json={"jobs": [job, {**job, "day_of_week": 9}]}).status_code == 422
    assert client.post("/predict/batch", json={"jobs": []}).status_code == 422
