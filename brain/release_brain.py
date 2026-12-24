import json, subprocess, time, urllib.parse
from datetime import datetime
from pathlib import Path

PROM = "/api/v1/namespaces/default/services/prometheus:9090/proxy/api/v1/query?"
MAX_ERROR, MAX_P95, MIN_REQUESTS = 0.05, 0.5, 20
STAGES = {1: 20, 4: 50}  # canary pods: traffic %

def judge(requests, errors, p95, base_rate=0.0, base_p95=0.0):
    if requests < MIN_REQUESTS or base_rate > MAX_ERROR or base_p95 > MAX_P95:
        return "WAIT"
    slow_limit = min(MAX_P95, max(base_p95 * 2, 0.15))
    return "BAD" if errors / requests > base_rate + 0.02 or p95 > slow_limit else "GOOD"

def decide(results):
    if results[-2:] == ["BAD"] * 2:
        return "ROLLBACK"
    if results[-4:] == ["GOOD"] * 4:
        return "PROMOTE"

def kubectl(*args, stdin=None):
    return subprocess.run(["kubectl", *args], input=stdin, check=True, capture_output=True, text=True).stdout

def query(q):
    data = json.loads(kubectl("get", "--raw", PROM + urllib.parse.urlencode({"query": q})))
    result = data["data"]["result"]
    value = float(result[0]["value"][1]) if result else 0.0
    return value if value == value else 0.0

def canary():
    spec = json.loads(kubectl("get", "deployment", "safeship-canary", "-o", "json"))
    c = spec["spec"]["template"]["spec"]["containers"][0]
    return c, {e["name"]: e.get("value", "") for e in c["env"]}

def apply_configmap(name, label, data):
    kubectl("apply", "-f", "-", stdin=json.dumps({"apiVersion": "v1", "kind": "ConfigMap",
            "metadata": {"name": name, "labels": {"safeship": label}}, "data": data}))

def publish(status, version, share, checks):
    apply_configmap("safeship-live", "live",
                    {"status": status, "version": version, "share": str(share), "checks": json.dumps(checks)})

def run_stage(replicas, share, version, checks):
    kubectl("scale", "deployment/safeship-canary", f"--replicas={replicas}")
    kubectl("rollout", "status", "deployment/safeship-canary", "--timeout=120s")
    publish("Warming up", version, share, checks)
    time.sleep(60)
    results = []
    for _ in range(12):
        try:
            total = query('sum(increase(payment_requests_total{track="canary"}[1m]))')
            errors = query('sum(increase(payment_requests_total{track="canary",status=~"5.."}[1m]))')
            p95 = query('histogram_quantile(0.95, sum by (le) (rate(payment_latency_seconds_bucket{track="canary"}[1m])))')
            s_total = query('sum(increase(payment_requests_total{track="stable"}[1m]))')
            s_errors = query('sum(increase(payment_requests_total{track="stable",status=~"5.."}[1m]))')
            s_p95 = query('histogram_quantile(0.95, sum by (le) (rate(payment_latency_seconds_bucket{track="stable"}[1m])))')
            results.append(judge(total, errors, p95, s_errors / s_total if s_total else 0, s_p95))
        except subprocess.CalledProcessError:
            total, errors, p95, s_total, s_errors, s_p95 = 0, 0, 0, 0, 0, 0
            results.append("WAIT")
        checks.append({"share": share, "requests": round(total), "errors": round(errors),
                       "p95": round(p95, 3) if p95 == p95 else 0, "verdict": results[-1],
                       "stable_rate": s_errors / s_total if s_total else 0, "stable_p95": round(s_p95, 3)})
        print(checks[-1], flush=True)
        publish("Testing", version, share, checks)
        if decide(results):
            return decide(results)
        time.sleep(15)
    return "ROLLBACK"  # fail safe

def promote():
    c, env = canary()
    kubectl("set", "env", "deployment/safeship-stable", *[f"{k}={v}" for k, v in env.items()])
    kubectl("set", "image", "deployment/safeship-stable", f"api={c['image']}")
    kubectl("rollout", "status", "deployment/safeship-stable")

def explain(checks):
    if checks and checks[-1]["verdict"] == "BAD":
        c = checks[-1]
        rate = c["errors"] / c["requests"]
        if rate > c["stable_rate"] + 0.02:
            return f"Errors {rate:.0%}, stable {c['stable_rate']:.0%}"
        return f"p95 {c['p95']} s, stable {c['stable_p95']} s"
    return "Not enough healthy data"

def main():
    started = time.time()
    version, checks = canary()[1]["APP_VERSION"], []
    for replicas, share in STAGES.items():
        decision = run_stage(replicas, share, version, checks)
        if decision == "ROLLBACK":
            break
    if decision == "PROMOTE":
        promote()
    kubectl("scale", "deployment/safeship-canary", "--replicas=0")
    publish("Promoted" if decision == "PROMOTE" else "Rolled back", version, share, checks)
    reason = "Healthy at every stage" if decision == "PROMOTE" else explain(checks)
    commit = subprocess.run(["git", "log", "-1", "--format=%h %s"], cwd=Path(__file__).parent,
                            capture_output=True, text=True).stdout.strip()
    seconds = round(time.time() - started)
    apply_configmap(f"release-{datetime.now():%Y%m%d-%H%M%S}", "release", {"decision": decision, "version": version, "reason": f"{reason} ({seconds} s)", "commit": commit})

    folder = Path(__file__).parent / "reports"
    folder.mkdir(exist_ok=True)
    report = folder / f"release-{datetime.now():%Y%m%d-%H%M%S}.md"
    report.write_text(f"# {version}: {decision}\n\n{reason}\nCommit: {commit}\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")
    print(f"{decision}. Report: {report}")
    if decision == "ROLLBACK":
        raise SystemExit(1)

if __name__ == "__main__":
    main()
