import json
import sys
from pathlib import Path

from openai import OpenAI

config = json.loads((Path.home() / ".config/opencode/opencode.json").read_text(encoding="utf-8-sig"))
client = OpenAI(
    base_url="https://llmproxy.uva.nl/v1",
    api_key=config["provider"]["uva"]["options"]["apiKey"],
)

with open(sys.argv[1], "rb") as audio:
    result = client.audio.transcriptions.create(model="whisper-large-v3", file=audio)
print(result.text)
