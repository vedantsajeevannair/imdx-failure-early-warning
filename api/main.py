"""HTTP API for the failure early-warning model.

POST /predict        one job   -> {p_fail, decision, reasons, model_version}
POST /predict/batch  up to 5,000 jobs in one call
GET  /health         is the model loaded, which version

Input is only the columns known at job start. Wrong types, missing fields or
impossible values (e.g. hour_of_day = 25, negative size) get HTTP 422.
New category values are NOT an error: they are accepted and sent to "review".
"""
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from imdx import config as C

MODEL_PATH = os.getenv("MODEL_PATH", str(C.ARTIFACT_DIR / "model.joblib"))
MAX_BATCH = int(os.getenv("MAX_BATCH", "5000"))

model = None


@asynccontextmanager
async def lifespan(app):
    global model
    model = joblib.load(MODEL_PATH)       # loaded once at startup, reused for every request
    yield


app = FastAPI(title="IMDX transfer failure early warning", version="1.0", lifespan=lifespan)


class Job(BaseModel):
    """One transfer job, as known at the moment it starts."""
    model_config = ConfigDict(extra="forbid")   # post-job columns like retry_count are rejected

    job_id: str = Field(min_length=1, max_length=64)
    tenant_id: str = Field(min_length=1, max_length=64)
    file_type: str = Field(min_length=1, max_length=32)
    size_mb: float = Field(gt=0)
    protocol: str = Field(min_length=1, max_length=32)
    source: str = Field(min_length=1, max_length=32)
    region: str = Field(min_length=1, max_length=32)
    job_start_ts: datetime
    hour_of_day: int = Field(ge=0, le=23)
    day_of_week: int = Field(ge=0, le=6)
    concurrent_jobs: int = Field(ge=0)
    queue_depth: int = Field(ge=0)
    dest_latency_ms: int = Field(ge=0)
    chunk_size_mb: int = Field(gt=0)
    quota_warning: Literal[0, 1]

    @model_validator(mode="after")
    def hour_and_day_match_timestamp(self):
        if self.job_start_ts.hour != self.hour_of_day or self.job_start_ts.weekday() != self.day_of_week:
            raise ValueError("hour_of_day / day_of_week do not match job_start_ts")
        return self


class Reason(BaseModel):
    feature: str
    effect: str
    value: str | float | int | None = None
    contribution_log_odds: float | None = None
    detail: str | None = None


class Prediction(BaseModel):
    job_id: str
    p_fail: float
    decision: Literal[1, 0, -1]
    decision_label: Literal["alert", "ok", "review"]
    reasons: list[Reason]
    model_version: str


class Batch(BaseModel):
    jobs: list[Job] = Field(min_length=1)


class BatchResponse(BaseModel):
    model_version: str
    count: int
    predictions: list[Prediction]


LABELS = {1: "alert", 0: "ok", -1: "review"}


def run(jobs: list[Job]) -> list[dict]:
    df = pd.DataFrame([j.model_dump() for j in jobs])
    df["job_start_ts"] = pd.to_datetime(df["job_start_ts"], utc=True).dt.tz_localize(None)
    out = model.predict(df)
    return [
        {"job_id": r.job_id, "p_fail": round(float(r.p_fail), 4), "decision": int(r.decision),
         "decision_label": LABELS[int(r.decision)], "reasons": r.reasons,
         "model_version": model.version}
        for r in out.itertuples(index=False)
    ]


@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": model is not None,
            "model_version": getattr(model, "version", None),
            "alert_threshold": getattr(model, "threshold", None)}


@app.post("/predict", response_model=Prediction, response_model_exclude_none=True)
def predict(job: Job):
    return run([job])[0]


@app.post("/predict/batch", response_model=BatchResponse, response_model_exclude_none=True)
def predict_batch(batch: Batch):
    if len(batch.jobs) > MAX_BATCH:
        raise HTTPException(status_code=413, detail=f"at most {MAX_BATCH} jobs per call")
    preds = run(batch.jobs)
    return {"model_version": model.version, "count": len(preds), "predictions": preds}
