# Requirements

## Problem
A bad release can break an application for all users at once.

## Functional
1. A code push triggers build, test and deploy.
2. A new version gets limited traffic first.
3. High errors or slow responses trigger automatic rollback.
4. A dashboard shows health, and each failure produces a report.

## Tools
Python, Git, Docker, Jenkins, Kubernetes (kind), Prometheus, Grafana
