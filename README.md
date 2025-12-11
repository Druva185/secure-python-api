This project demonstrates a secure architecture for executing untrusted Python code using **FastAPI**, **Redis**, and **Docker sandboxing**. It is a DevOps practice project showing multi-container orchestration, background workers, and safe execution environments.

---

##  Features

- Safe Python execution inside isolated Docker containers  
- API container **cannot** access Docker socket  
- Executor container **does** access Docker socket to run jobs  
- Redis-based job queue  
- Timeout, memory limits, PID limits, non-root user  
- Read-only file mounts  
- Network disabled inside sandbox container  

---

## 🧱 Project Structure

secure-python-api/
├── app.py # FastAPI API service
├── executor.py # Worker service that runs sandboxed jobs
├── Dockerfile # API container
├── Dockerfile.executor # Executor container
├── docker-compose.yml # Orchestration
├── requirements.txt # API dependencies
└── README.md

yaml

---

## 🟦 Architecture Overview

**API (FastAPI)**  
→ pushes jobs into  
**Redis queue**  
→ Executor pops jobs and runs code inside  
**Sandboxed Docker containers** (python:3.11-slim)

API has **no Docker access**.  
Executor is the only component that touches `/var/run/docker.sock`.

---

## ▶️ How to Run

### 1. Start all services
```bash
docker-compose up -d --build
2. Check containers
bash
Copy code
docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"
3. Check logs
API logs:

bash
Copy code
docker logs -f python-api
Executor logs:

bash
Copy code
docker logs -f python-executor
🧪 Submit Code for Execution
1. Submit a Python program
bash
Copy code
JOB_ID=$(curl -sS -X POST http://localhost:8000/run \
  -H "Content-Type: application/json" \
  -d '{"code":"print(\"Hello from Executor!\")"}' \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['job_id'])")

echo "JOB_ID=$JOB_ID"
2. Get the result
bash
Copy code
curl -sS http://localhost:8000/result/$JOB_ID | python3 -m json.tool
Example result:

json
Copy code
{
  "status": "finished",
  "stdout": "Hello from Executor!\n",
  "stderr": "",
  "exit_code": 0
}
 Security Measures
Security Feature	Description
API cannot access Docker	Prevents privilege escalation
Executor uses Docker socket	Only worker can run sandboxes
Non-root user (UID 1000)	Safer container execution
network_disabled=True	No internet inside sandbox
mem_limit="128m"	Stops memory abuse
pids_limit=64	Prevents fork bombs
Timeout enforcement	Stops infinite loops
Read-only file mounts	Protects host filesystem

 API Endpoints
POST /run
Submit code.

Response:

json
Copy code
{
  "job_id": "<uuid>",
  "status": "queued"
}
GET /result/{job_id}
Get status or final output.

Responses:

queued

running

finished

error

Stop Everything
bash
Copy code
docker-compose down
