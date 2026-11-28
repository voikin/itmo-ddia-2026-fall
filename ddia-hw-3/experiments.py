import os
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
PRODUCERS = ["p1", "p2", "p3"]
CONSUMERS = ["c1", "c2", "c3"]


def compose(*args, env=None, check=True):
    p = subprocess.run(["docker", "compose", *args], cwd=ROOT,
                       env=dict(os.environ, **(env or {})), stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=240)
    if check and p.returncode:
        raise RuntimeError(f"{args}: {p.stdout}")
    return p


def note(msg):
    print(msg, flush=True)
    with report.open("a") as file:
        print(msg, file=file)


def start(*services, **env):
    compose("up", "-d", "--no-deps", *services, env=env)


def verification():
    compose("stop", *PRODUCERS)
    for _ in range(90):
        p = compose("run", "--rm", "-T", "--no-deps", "verify", check=False)
        if p.returncode == 0:
            note(p.stdout[p.stdout.index(os.getenv("GITHUB_LOGIN", "voikin") + " "):].strip())
            return
        time.sleep(1)
    raise RuntimeError(p.stdout)


def topology(broker):
    output = compose("exec", "-T", broker, "/opt/kafka/bin/kafka-topics.sh",
                     "--bootstrap-server", "localhost:9092", "--describe", "--topic", "events").stdout
    for line in output.splitlines():
        if "Partition:" in line:
            note(" ".join(line.split()))


def progress():
    query = """from common import ledger,sink
print('acked=',sum(ledger(i).execute('select count(*) from generated where sent').fetchone()[0] for i in (1,2,3)),
      'sink=',sink().execute('select count(*) from processed').fetchone()[0])"""
    note(compose("exec", "-T", "p1", "python", "-c", query).stdout.strip())


def compare_keys_with_slow_consumer():
    start("c2", PROCESSING_DELAY_MS="100")
    try:
        for mode in ("user_id", "none"):
            note(f"KEY_MODE={mode} RATE=24 c2 PROCESSING_DELAY_MS=100")
            start(*PRODUCERS, KEY_MODE=mode, RATE="24")
            time.sleep(10)
            verification()
    finally:
        start("c2")


if __name__ == "__main__":
    EVIDENCE.mkdir(exist_ok=True)
    run = datetime.now().strftime("%Y%m%d-%H%M%S")
    report = EVIDENCE / f"{run}-1.txt"
    start("c1", "c3", *PRODUCERS)
    start("c2", COMMIT_DELAY_MS="180")
    time.sleep(12)
    note("SIGKILL c2")
    compose("kill", "-s", "SIGKILL", "c2")
    time.sleep(11)
    log = compose("logs", "--since", "40s", "--no-color", *CONSUMERS).stdout
    note("\n".join(x for x in log.splitlines() if any(
        token in x for token in ("assign [", "resume partition=", "duplicate partition=", "revoke ["))))
    start("c2")
    verification()

    report = EVIDENCE / f"{run}-2.txt"
    start(*PRODUCERS)
    time.sleep(4)
    note("Three brokers")
    topology("b3")
    compose("stop", "b1")
    time.sleep(5)
    note("b1 stopped")
    topology("b3")
    progress()
    time.sleep(3)
    progress()
    compose("stop", "b2")
    note("b1 and b2 stopped")
    time.sleep(5)
    progress()
    time.sleep(5)
    progress()
    compose("start", "b1", "b2")
    time.sleep(15)
    note("Restored")
    topology("b3")
    progress()
    verification()

    report = EVIDENCE / f"{run}-3.txt"
    note("KEY_MODE=none (cumulative totals, baseline in experiment 2)")
    start(*PRODUCERS, KEY_MODE="none")
    time.sleep(18)
    verification()
    compare_keys_with_slow_consumer()
