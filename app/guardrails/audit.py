"""L6 control 24: OpenTelemetry spans plus security events. No claim content is logged."""
import json
import os
from datetime import datetime, timezone

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult

from app.config import VAR


class FileExporter(SpanExporter):
    def export(self, spans):
        with (VAR / "otel_spans.jsonl").open("a", encoding="utf-8") as f:
            for s in spans:
                f.write(json.dumps({"name": s.name, "start": s.start_time, "end": s.end_time,
                                    "attributes": dict(s.attributes or {})}) + "\n")
        return SpanExportResult.SUCCESS


provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(FileExporter()))
tracer = provider.get_tracer("cliniq")


def event(kind, severity="info", **data):
    """Sigma-style security event, one JSON line each."""
    row = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "rule": kind, "level": severity, **data}
    with (VAR / "security_events.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + os.linesep)
    with tracer.start_as_current_span(kind) as span:
        for k, v in data.items():
            span.set_attribute(k, str(v))
