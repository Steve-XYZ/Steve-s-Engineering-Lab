import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import Status, StatusCode

provider = TracerProvider()
exporter = InMemorySpanExporter()
provider.add_span_processor(SimpleSpanProcessor(exporter))
tracer = provider.get_tracer("lab-006")
origins = ["auth", "wallet", "db", "provider"]
plan = {f"request-{i}": origins[i % 4] if i < 16 else None for i in range(24)}

def settle(item):
    request_id, injected = item
    def call(component, body=lambda: None):
        with tracer.start_as_current_span(component, record_exception=False,
                                          set_status_on_exception=False) as span:
            span.set_attribute("request.id", request_id)
            span.set_attribute("component", component)
            try:
                if component == injected:
                    raise RuntimeError("operation failed")
                body()
                span.set_status(Status(StatusCode.OK))
            except RuntimeError:
                span.set_status(Status(StatusCode.ERROR, "operation failed"))
                raise
    try:
        call("api", lambda: (call("auth"), call("wallet", lambda: (call("db"), call("provider")))))
        return request_id, "ok"
    except RuntimeError:
        return request_id, "failed"

def diagnose(spans):
    groups = defaultdict(list)
    for span in spans:
        groups[span.attributes["request.id"]].append(span)
    result = {}
    for key, group in groups.items():
        roots = [s for s in group if s.parent is None]
        assert len(roots) == 1
        assert len({s.context.trace_id for s in group}) == 1
        errors = [s for s in group if s.status.status_code == StatusCode.ERROR]
        error_parents = {s.parent.span_id for s in errors if s.parent}
        leaves = [s for s in errors if s.context.span_id not in error_parents]
        result[key] = None if not errors else leaves[0].attributes["component"] if len(leaves) == 1 else "ambiguous"
    return result

with ThreadPoolExecutor(max_workers=4) as pool:
    log = dict(pool.map(settle, plan.items()))
spans = exporter.get_finished_spans()
predicted = diagnose(spans)
failed = [r for r, origin in plan.items() if origin]
# Root-only logs contain no component attribution; report unknown rather than guess.
baseline = {r: None if status == "ok" else "unknown" for r, status in log.items()}
assert all(log[r] == ("failed" if plan[r] else "ok") for r in plan)
assert predicted == plan
print("EVIDENCE " + json.dumps({"expected": plan, "root_log": log, "trace_diagnosis": predicted}, sort_keys=True))
print("RESULT " + json.dumps({"id": "006", "sdk": version("opentelemetry-sdk"),
    "requests": len(plan), "injectedFailures": len(failed),
    "rootLogAttributed": sum(baseline[r] == plan[r] for r in failed),
    "traceAttributed": sum(predicted[r] == plan[r] for r in failed),
    "cleanFalsePositives": sum(predicted[r] is not None for r in plan if plan[r] is None),
    "spans": len(spans), "logRecords": len(log)}))
provider.shutdown()

