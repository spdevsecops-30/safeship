import os
import random
import time

from flask import Flask, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

VERSION = os.getenv("APP_VERSION", "v1")
FAILURE_RATE = float(os.getenv("FAILURE_RATE", "0"))
DELAY_MS = int(os.getenv("DELAY_MS", "0"))

app = Flask(__name__)
REQUESTS = Counter("payment_requests_total", "Payment requests", ["version", "status"])
LATENCY = Histogram("payment_latency_seconds", "Payment latency", ["version"])


def reply(body, status):
    REQUESTS.labels(VERSION, str(status)).inc()
    return jsonify(body), status


@app.get("/health")
def health():
    return jsonify(status="ok", version=VERSION)


@app.post("/pay")
def pay():
    with LATENCY.labels(VERSION).time():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return reply({"error": "JSON body required"}, 400)
        upi, amount = data.get("upi_id"), data.get("amount")
        if not isinstance(upi, str) or "@" not in upi:
            return reply({"error": "invalid upi_id"}, 400)
        if type(amount) not in (int, float) or not 0 < amount <= 100000:
            return reply({"error": "invalid amount"}, 400)

        time.sleep(DELAY_MS / 1000)
        if random.random() < FAILURE_RATE:
            return reply({"status": "FAILED", "version": VERSION}, 500)
        return reply({"status": "SUCCESS", "version": VERSION}, 200)


@app.get("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}
