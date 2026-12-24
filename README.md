# SafeShip

A release safety platform: each new version gets a small share of traffic first, and is promoted or rolled back automatically.

## Problem
A bad release can break an application for all users at once.

## Architecture
```mermaid
flowchart LR
  Dev[git push] --> J[Jenkins: test, build, scan]
  J --> C[Canary on Kubernetes]
  C --> P[Prometheus]
  P --> B[Release brain]
  B -->|healthy| S[Promote: 20% > 50% > 100%]
  B -->|errors or slow| R[Rollback]
  B --> D[Dashboard]
```

## Features
- Progressive canary release with automatic rollback (canary compared with the stable baseline for errors and latency)
- Trivy gate for fixable critical vulnerabilities
- Release history and change failure rate on a custom dashboard
- Prometheus metrics and Grafana dashboard as code

## Tested results (local kind cluster, simulated traffic)
- Slow release (p95 0.988 s, no errors): rolled back at 20% traffic
- Release with injected payment failures: rolled back
- Good release promoted with 0 dropped requests in the load test

## Stack
Python, Flask, Docker, Jenkins, Kubernetes (kind), Prometheus, Grafana, Trivy

## Limitations
Single-node lab; the payment API is a mock; rollback decisions use a short time window.
