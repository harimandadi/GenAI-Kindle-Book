"""A pretend model provider, to test a gateway for free."""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def handler(name, status):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            size = int(self.headers.get("Content-Length", 0))
            asked = json.loads(self.rfile.read(size))
            body = {"error": {"message": "provider is down"}}
            if status == 200:
                body = {
                    "id": "x", "object": "chat.completion",
                    "created": 0, "model": asked["model"],
                    "choices": [{
                        "index": 0, "finish_reason": "stop",
                        "message": {"role": "assistant",
                                    "content": f"from {name}"}}],
                    "usage": {"prompt_tokens": 12,
                              "completion_tokens": 3,
                              "total_tokens": 15}}
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            print(f"[{name}] {asked['model']} -> {status}",
                  flush=True)

        def log_message(self, *args):
            pass                 # we print our own line above
    return Handler

if __name__ == "__main__":
    port, name, status = sys.argv[1:4]
    ThreadingHTTPServer(
        ("127.0.0.1", int(port)),
        handler(name, int(status))).serve_forever()
