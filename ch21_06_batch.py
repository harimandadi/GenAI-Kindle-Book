"""Work that can wait: many prompts, one job, lower price."""
import json
import os

def build_lines(items, model, instruction):
    """items is {id: text}. One JSON request per line."""
    return [json.dumps({
        "custom_id": key, "method": "POST",
        "url": "/v1/chat/completions",
        "body": {"model": model, "messages": [
            {"role": "system", "content": instruction},
            {"role": "user", "content": text}]}})
        for key, text in items.items()]

def submit(client, path, lines):
    with open(path, "w", encoding="utf-8") as out:
        out.write("\n".join(lines) + "\n")
    with open(path, "rb") as data:
        uploaded = client.files.create(file=data, purpose="batch")
    return client.batches.create(
        input_file_id=uploaded.id,
        endpoint="/v1/chat/completions",
        completion_window="24h").id

def read_results(jsonl):
    """Match by custom_id: the order is not guaranteed."""
    answers, failed = {}, []
    for line in jsonl.splitlines():
        row = json.loads(line)
        reply = row.get("response") or {}
        if row.get("error") or reply.get("status_code") != 200:
            failed.append(row["custom_id"])
        else:
            choice = reply["body"]["choices"][0]
            answers[row["custom_id"]] = choice["message"]["content"]
    return answers, failed

def run_together(model, prompts, at_once=4):
    """Not the Batch API: parallel calls, full price, now."""
    return model.batch(
        prompts, config={"max_concurrency": at_once},
        return_exceptions=True)

if __name__ == "__main__":
    from openai import OpenAI
    notes = {"APP-2026-002": "Income proof is older than 3 months."}
    lines = build_lines(
        notes, os.getenv("OPENAI_MODEL", "gpt-6-luna"),
        "Summarise this referral note for a loan officer.")
    print(submit(OpenAI(), "batch_input.jsonl", lines))
