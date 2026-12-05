# 017: Distributed incidents in the actual Aspire Dashboard

Three separate Python HTTP services (checkout, inventory, carrier) communicate over loopback. OpenTelemetry propagates W3C context over HTTP and exports traces and structured logs to a real standalone Aspire Dashboard container. Six scenarios cover clean checkout, inventory failure, carrier failure, slow carrier, broken trace propagation, and a transient carrier failure recovered by retry.

An independent plan specifies the expected response and failure origin. The diagnostic program reads the dashboard's own HTTP telemetry API, not an in-memory SDK exporter, and correlates spans and logs by trace and span ID. It must identify the two connected failures, recognize the recovered retry and slow downstream span, and report missing context rather than guess a cause. Playwright opens the real dashboard trace detail and structured logs pages and checks displayed data. Screenshots and raw dashboard exports are retained as artifacts.

Requires Docker, Python dependencies in requirements-round2.txt, and Chromium installed with playwright. Run:

    docker run --rm -d --name lab-aspire -p 127.0.0.1:18888:18888 -p 127.0.0.1:4318:18890 -e ASPIRE_DASHBOARD_UNSECURED_ALLOW_ANONYMOUS=true -e Dashboard__Api__Enabled=true -e Dashboard__Api__AuthMode=Unsecured mcr.microsoft.com/aspire/dashboard:13.6.5
    python3 experiments/017-aspire-distributed-incidents/run.py
    docker rm -f lab-aspire

Only synthetic telemetry and loopback ports are allowed. This is an actual dashboard trace/log investigation, not an in-memory exporter substitute. It does not measure agent investigation time, production observability cost or retention under sustained traffic.
