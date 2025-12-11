import os
import uuid
import json
from fastapi import FastAPI
from pydantic import BaseModel
import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
r = redis.from_url(REDIS_URL, decode_responses=True)

app = FastAPI()

class CodeRequest(BaseModel):
    code: str

@app.post("/run")
def run_code(data: CodeRequest):
    job_id = str(uuid.uuid4())
    job = {
        "id": job_id,
        "code": data.code,
        "status": "queued"
    }
    # Push job onto Redis queue (list)
    r.lpush("jobs", json.dumps(job))
    # Store initial job record (short TTL)
    r.set(f"job:{job_id}", json.dumps({"status": "queued"}), ex=3600)
    return {"job_id": job_id, "status": "queued"}

@app.get("/result/{job_id}")
def get_result(job_id: str):
    val = r.get(f"job:{job_id}")
    if not val:
        return {"error": "job not found or expired"}
    return json.loads(val)
