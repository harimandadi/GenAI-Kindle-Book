"""Keep poisoned documents out of the search results."""
from ch20_01_input_guard import blocked, find_attack

def split_suspicious(chunks):
    """(safe, quarantined): people must read the second list."""
    safe, quarantined = [], []
    for chunk in chunks:
        reason = find_attack(chunk.page_content)
        if reason:
            blocked("document", reason)
            quarantined.append(chunk)
        else:
            safe.append(chunk)
    return safe, quarantined

def quarantine(retriever):
    """The same kind of search, without the suspicious chunks."""
    safe, held = split_suspicious(retriever.chunks.values())
    held_ids = {c.metadata["id"] for c in held}

    class Filtered(type(retriever)):
        def vector(self, query, product=None, k=8):
            # the stored index may still return a held chunk
            found = super().vector(
                query, product, k + len(held_ids))
            return [i for i in found if i not in held_ids][:k]

    return Filtered(safe, retriever.store), sorted(held_ids)
