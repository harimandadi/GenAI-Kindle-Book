"""Read the stream the way a web or mobile app would."""
import json
import httpx

def events(lines):
    """Turn server-sent event lines into (event, data) pairs."""
    name, data = "message", []
    for line in lines:
        if line.startswith("event: "):
            name = line[7:]
        elif line.startswith("data: "):
            data.append(line[6:])
        elif not line and data:
            yield name, json.loads("\n".join(data))
            name, data = "message", []

def ask(client, token, text, conversation="c1"):
    with client.stream(
            "POST", "/v1/questions/stream",
            headers={"Authorization": f"Bearer {token}"},
            json={"text": text, "conversation_id": conversation}) as r:
        r.raise_for_status()
        yield from events(r.iter_lines())

if __name__ == "__main__":
    from dotenv import load_dotenv
    from ch17_01_settings import load_settings
    from ch17_02_identity import make_token
    load_dotenv()
    token = make_token("C-1", "customer", load_settings())
    with httpx.Client(base_url="http://127.0.0.1:8000",
                      timeout=60) as client:
        for name, data in ask(client, token,
                              "What is the late fee on a home loan?"):
            print(name, data)
