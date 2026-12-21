import logging

import requests
from anyio import from_thread
from backend.app.cancellation import current

from backend.app.config import settings


logger = logging.getLogger(__name__)
OLLAMA_URL = f"{settings.ollama_base_url}/api/generate"
MODEL_NAME = settings.ollama_model


def ask_ollama(prompt: str, json_mode: bool | dict = False, *, model: str | None = None, temperature: float | None = None) -> str:
    payload = {
        "model": model or MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "keep_alive": settings.ollama_keep_alive,
    }
    if json_mode:
        payload["format"] = json_mode if isinstance(json_mode, dict) else "json"

    if temperature is not None:
        payload["options"] = {"temperature": temperature}

    job = current.get()
    if job is not None:
        return parse_response(from_thread.run(job.post, OLLAMA_URL, payload))

    try:
        response = requests.post(
            OLLAMA_URL,
            json=payload,
            timeout=settings.ollama_timeout,
        )
    except requests.Timeout:
        logger.warning(
            "Ollama request timed out after %.1f seconds.",
            settings.ollama_timeout,
        )
        raise TimeoutError("Ollama request timed out.") from None
    except requests.ConnectionError:
        logger.error("Could not connect to the configured Ollama service.")
        raise ConnectionError("Could not connect to the Ollama service.") from None
    except requests.RequestException as error:
        logger.error("Ollama request failed (%s).", type(error).__name__)
        raise RuntimeError("Ollama request failed.") from None

    try:
        response.raise_for_status()
    except requests.HTTPError:
        logger.warning("Ollama returned HTTP %s.", response.status_code)
        raise RuntimeError(
            f"Ollama returned HTTP {response.status_code}."
        ) from None

    return parse_response(response)


def parse_response(response):
    try:
        data = response.json()
    except ValueError:
        logger.error("Ollama returned invalid JSON.")
        raise RuntimeError("Ollama returned an invalid response.") from None

    if not isinstance(data, dict) or not isinstance(data.get("response"), str):
        logger.error("Ollama response did not contain generated text.")
        raise RuntimeError("Ollama returned an invalid response.")

    if data.get("done_reason") == "length":
        raise RuntimeError("Ollama output exceeded the context limit.")
    logger.info("Ollama completed: input=%s output=%s duration_ns=%s",
                data.get("prompt_eval_count"), data.get("eval_count"), data.get("total_duration"))
    return data["response"]
