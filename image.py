import base64
import json
import sys
from pathlib import Path

from openai import OpenAI

config = json.loads((Path.home() / ".config/opencode/opencode.json").read_text(encoding="utf-8-sig"))
client = OpenAI(
    base_url="https://llmproxy.uva.nl/v1",
    api_key=config["provider"]["uva"]["options"]["apiKey"],
)

result = client.images.generate(model="default-image", prompt=sys.argv[1])
Path("image.png").write_bytes(base64.b64decode(result.data[0].b64_json))
print("Opgeslagen als image.png")
