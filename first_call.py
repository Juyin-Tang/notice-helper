import os
import requests 
from dotenv import load_dotenv


load_dotenv()

base_url = os.getenv("LLM_BASE_URL").rstrip("/")
model = os.getenv("LLM_MODEL")
api_key = os.getenv("LLM_API_KEY")

print("base_url:", base_url)
print("model:", model)
print("api_key length:", len(api_key))

response = requests.post(
    f"{base_url}/chat/completions", 
    headers={"Authorization": f"Bearer {api_key}"},
    json={
        "model": model,
        "messages": [
            {"role":"system", "content":"You explain Finnish to international students in simple English."},
            {"role":"user", "content":"What does 'Ilmoittaudu 7.12. mennessä' mean?"}
        ],
    },
    timeout=60,
)


if not response.ok:
    print(response.text) 
else:
    print(response.json()["choices"][0]["message"]["content"])