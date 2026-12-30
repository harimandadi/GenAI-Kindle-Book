"""Send your own spans with OpenTelemetry."""
import os
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter)

def langsmith_exporter(env=None):
    env = os.environ if env is None else env
    base = env.get("LANGSMITH_ENDPOINT",
                   "https://api.smith.langchain.com")
    return OTLPSpanExporter(
        endpoint=f"{base.rstrip('/')}/otel/v1/traces",
        headers={
            "x-api-key": env["LANGSMITH_API_KEY"],
            "Langsmith-Project":
                env.get("LANGSMITH_PROJECT", "default")})

def make_tracer(processor=None):
    provider = TracerProvider()
    provider.add_span_processor(
        processor or BatchSpanProcessor(langsmith_exporter()))
    return provider.get_tracer("loan-assistant"), provider

def load_rates(tracer, rows):
    """A plain Python job that LangChain cannot see."""
    with tracer.start_as_current_span("load_rates") as span:
        span.set_attribute("langsmith.span.kind", "tool")
        good = [r for r in rows if r.get("value") is not None]
        span.set_attribute("rows.read", len(rows))
        span.set_attribute("rows.loaded", len(good))
        return good

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    tracer, provider = make_tracer()
    print(load_rates(tracer, [{"value": 2}, {"value": None}]))
    provider.shutdown()      # sends what is still waiting
