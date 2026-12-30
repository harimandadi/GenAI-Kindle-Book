"""Answer the same public policy question once, not 500 times."""
import hashlib
import json
import threading
import time
from prometheus_client import Counter

LOOKUPS = Counter("answer_cache_total", "Lookups", ["result"])

def index_version(chunks):
    """Changes when any policy text changes."""
    text = "".join(sorted(c.page_content for c in chunks))
    return hashlib.sha256(text.encode()).hexdigest()[:12]

class AnswerCache:
    def __init__(self, version, seconds=3600, size=1000,
                 clock=time.monotonic):
        self.version, self.seconds = version, seconds
        self.size, self.clock = size, clock
        self.items, self.guard = {}, threading.Lock()

    def key(self, tenant, question):
        words = " ".join(question.lower().split())
        raw = json.dumps([tenant, self.version, words])
        return hashlib.sha256(raw.encode()).hexdigest()

    def get(self, tenant, question):
        with self.guard:
            item = self.items.get(self.key(tenant, question))
        found = bool(item) and item[0] > self.clock()
        LOOKUPS.labels("hit" if found else "miss").inc()
        return dict(item[1]) if found else None

    def put(self, tenant, question, answer):
        with self.guard:
            if len(self.items) >= self.size:    # drop oldest
                self.items.pop(next(iter(self.items)))
            self.items[self.key(tenant, question)] = (
                self.clock() + self.seconds, dict(answer))

class CachedPolicy:
    """Same invoke/stream as the graph. First questions only."""
    def __init__(self, graph, cache, tenant="retail"):
        self.graph, self.cache, self.tenant = graph, cache, tenant

    def lookup(self, question, config):
        if self.graph.get_state(config).values.get("history"):
            return False, None   # a follow-up needs its context
        hit = self.cache.get(self.tenant, question)
        if hit:                  # remember it for follow-ups
            self.graph.update_state(
                config, {"question": question,
                         "history": [question], **hit},
                as_node="generate")
        return True, hit

    def keep(self, question, result):
        if result.get("sources"):   # never cache "not found"
            self.cache.put(self.tenant, question, {
                "answer": result["answer"],
                "sources": result["sources"]})

    def invoke(self, inputs, config, **options):
        first, hit = self.lookup(inputs["question"], config)
        if hit:
            return hit
        result = self.graph.invoke(inputs, config, **options)
        if first:
            self.keep(inputs["question"], result)
        return result

    def stream(self, inputs, config, **options):
        first, hit = self.lookup(inputs["question"], config)
        if hit:
            yield {"cache": hit}
            return
        for step in self.graph.stream(inputs, config, **options):
            for update in step.values():
                if first and "answer" in (update or {}):
                    self.keep(inputs["question"], update)
            yield step

def app():
    """uvicorn ch21_05_cache:app --factory"""
    from ch12_04_persistent import open_index
    from ch20_06_guarded_app import app as guarded_app
    version = index_version(open_index()[0].chunks.values())
    cache = AnswerCache(version)
    return guarded_app(
        wrap=lambda graph: CachedPolicy(graph, cache))
