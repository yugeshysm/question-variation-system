"""Select the local reviewer per request, including after a completed pull."""
import requests

from backend.app.config import settings


def select_reviewer():
    generator = settings.ollama_model
    target = settings.ollama_reviewer_model or "llama3.2:3b"
    try:
        response = requests.get(settings.ollama_base_url + "/api/tags", timeout=2)
        response.raise_for_status()
        models = {m["name"]: m["digest"] for m in response.json()["models"]}
        if models.get(target) and models.get(generator) and models[target] != models[generator]:
            return target
    except (requests.RequestException, ValueError, KeyError, TypeError):
        pass
    return generator
