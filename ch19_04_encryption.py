"""Encrypt checkpoint blobs when a key is configured."""
import os
from langgraph.checkpoint.serde.encrypted import EncryptedSerializer

def serializer():
    if not os.environ.get("LANGGRAPH_AES_KEY"):
        return None          # development only
    return EncryptedSerializer.from_pycryptodome_aes()
