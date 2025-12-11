import os
import time
import json
import tempfile
import redis
import docker
import traceback

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
r = redis.from_url(REDIS_URL, decode_responses=True)
client = docker.from_env()

QUEUE_NAME = "jobs"
RESULT_TTL = 3600  # seconds
MAX_RUNTIME = int(os.getenv("MAX_RUNTIME", "5"))  # seconds

def ensure_readable_by_uid(path, uid=1000, gid=1000):
    try:
        # set permissive read for user/group/others
        os.chmod(path, 0o644)
    except Exception:
        pass
    try:
        # try to chown to the target uid/gid (executor container usually runs as root)
        os.chown(path, uid, gid)
    except Exception:
        # may fail if not privileged; ignore
        pass

def run_job(job):
    job_id = job["id"]
    code = job["code"]

    tf = tempfile.NamedTemporaryFile(delete=False, suffix=".py", prefix=f"job_{job_id}_")
    tf.write(code.encode())
    tf.flush()
    tf.close()
    host_path = tf.name
    container_path = f"/workspace/{os.path.basename(host_path)}"

    # make file readable by the non-root user we will use inside the sandbox
    ensure_readable_by_uid(host_path, uid=1000, gid=1000)

    r.set(f"job:{job_id}", json.dumps({"status": "running"}), ex=RESULT_TTL)

    container = None
    try:
        container = client.containers.run(
            image="python:3.11-slim",
            command=f"python {container_path}",
            volumes={host_path: {"bind": container_path, "mode": "ro"}},
            network_disabled=True,
            mem_limit="128m",
            pids_limit=64,
            remove=False,
            user="1000:1000",
            detach=True,
            stdin_open=False
        )

        start = time.time()
        while True:
            container.reload()
            status = container.status
            if status != "running":
                break
            if (time.time() - start) > MAX_RUNTIME:
                try:
                    container.kill()
                except Exception:
                    pass
                break
            time.sleep(0.2)

        stdout = container.logs(stdout=True, stderr=False).decode(errors="replace")
        stderr = container.logs(stdout=False, stderr=True).decode(errors="replace")
        try:
            exit_code = container.wait(timeout=1).get("StatusCode", None)
        except Exception:
            exit_code = None

        if exit_code == 0:
            result = {"status": "finished", "stdout": stdout, "stderr": stderr, "exit_code": 0}
        else:
            result = {"status": "finished" if exit_code == 0 else "error",
                      "stdout": stdout,
                      "stderr": stderr,
                      "exit_code": exit_code}
    except Exception as e:
        tb = traceback.format_exc()
        result = {"status": "error", "stdout": "", "stderr": str(e), "traceback": tb}
    finally:
        try:
            if container is not None:
                container.remove(force=True)
        except Exception:
            pass
        try:
            os.remove(host_path)
        except Exception:
            pass

    r.set(f"job:{job_id}", json.dumps(result), ex=RESULT_TTL)

def main_loop():
    print("Executor started, waiting for jobs...")
    while True:
        try:
            item = r.brpop(QUEUE_NAME, timeout=5)
            if item:
                _, payload = item
                job = json.loads(payload)
                print("Got job:", job["id"])
                run_job(job)
            else:
                time.sleep(0.5)
        except Exception as e:
            print("Executor error:", e)
            time.sleep(1)

if __name__ == "__main__":
    main_loop()
