import json, subprocess, time, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path

MAX_ERROR, MAX_P95, MIN_REQUESTS = 0.05, 0.5, 20

def judge(requests, errors, p95):
    if requests < MIN_REQUESTS:
        return "WAIT"
    return "BAD" if errors / requests > MAX_ERROR or p95 > MAX_P95 else "GOOD"

def decide(results):
    if results[-2:] == ["BAD"] * 2:
        return "ROLLBACK"
    if results[-4:] == ["GOOD"] * 4:
        return "PROMOTE"

def query(q):
    path = "/api/v1/namespaces/default/services/prometheus:9090/proxy/api/v1/query?"
    result = json.loads(kubectl("get", "--raw", path + urllib.parse.urlencode({"query": q})))["data"]["result"]
    return float(result[0]["value"][1]) if result else 0.0

def kubectl(*args):
    return subprocess.run(["kubectl", *args], check=True, capture_output=True, text=True).stdout

def promote():
    spec = json.loads(kubectl("get", "deployment", "safeship-canary", "-o", "json"))
    c = spec["spec"]["template"]["spec"]["containers"][0]
    kubectl("set", "env", "deployment/safeship-stable", *[f"{e['name']}={e['value']}" for e in c["env"]])
    kubectl("set", "image", "deployment/safeship-stable", f"api={c['image']}")
    kubectl("rollout", "status", "deployment/safeship-stable")

def main():
    results, rows, decision = [], [], None
    print("Warming up 60s...")
    time.sleep(60)
    for n in range(1, 13):
        try:
            total = query('sum(increase(payment_requests_total{track="canary"}[1m]))')
            errors = query('sum(increase(payment_requests_total{track="canary",status=~"5.."}[1m]))')
            p95 = query('histogram_quantile(0.95, sum by (le) (rate(payment_latency_seconds_bucket{track="canary"}[1m])))')
            verdict = judge(total, errors, p95)
            row = f"| {n} | {total:.0f} | {errors:.0f} | {p95:.3f} | {verdict} |"
        except (OSError, subprocess.CalledProcessError) as exc:
            verdict, row = "WAIT", f"| {n} | - | - | - | Prometheus error: {exc} |"
        results.append(verdict)
        rows.append(row)
        print(row)
        decision = decide(results)
        if decision:
            break
        time.sleep(15)

    decision = decision or "ROLLBACK"  # fail safe
    if decision == "PROMOTE":
        promote()
    kubectl("scale", "deployment/safeship-canary", "--replicas=0")

    folder = Path(__file__).parent / "reports"
    folder.mkdir(exist_ok=True)
    report = folder / f"release-{datetime.now():%Y%m%d-%H%M%S}.md"
    report.write_text(f"# Release decision: {decision}\n\n| Check | Requests | Errors | p95 (s) | Verdict |\n|---|---|---|---|---|\n" + "\n".join(rows) + "\n")
    print(f"{decision}. Report: {report}")
    if decision == "ROLLBACK":
        raise SystemExit(1)

if __name__ == "__main__":
    main()
