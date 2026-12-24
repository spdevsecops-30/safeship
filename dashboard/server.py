import json, subprocess, urllib.parse
from flask import Flask, jsonify

app = Flask(__name__)
PROM = "/api/v1/namespaces/default/services/prometheus:9090/proxy/api/v1/query?"

def kubectl(*args):
    return json.loads(subprocess.run(["kubectl", *args], check=True, capture_output=True, text=True, timeout=10).stdout)

def deployment(name):
    d = kubectl("get", "deployment", name, "-o", "json")
    env = {e["name"]: e.get("value", "") for e in d["spec"]["template"]["spec"]["containers"][0]["env"]}
    return {"version": env.get("APP_VERSION", "?"), "pods": d["status"].get("readyReplicas", 0)}

def rates(selector):
    query = f"sum by (version) (rate(payment_requests_total{selector}[1m]))"
    result = kubectl("get", "--raw", PROM + urllib.parse.urlencode({"query": query}))["data"]["result"]
    return {r["metric"]["version"]: float(r["value"][1]) for r in result}

@app.get("/")
def home():
    return app.send_static_file("index.html")

@app.get("/api/status")
def status():
    try:
        total, errors = rates(""), rates('{status=~"5.."}')
        items = kubectl("get", "configmap", "-l", "safeship=release", "-o", "json")["items"]
        releases = [{**i["data"], "time": i["metadata"]["creationTimestamp"]} for i in items]
        live = kubectl("get", "configmap", "-l", "safeship=live", "-o", "json")["items"]
        return jsonify(
            live=live[0]["data"] if live else None,
            stable=deployment("safeship-stable"),
            canary=deployment("safeship-canary"),
            error_rate={v: errors.get(v, 0) / r for v, r in total.items() if r > 0},
            releases=sorted(releases, key=lambda r: r["time"], reverse=True),
        )
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        return jsonify(error="Cannot read the cluster"), 503

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000)
