import logging

import requests

from backend.app.config import settings


logger = logging.getLogger(__name__)
OLLAMA_URL = f"{settings.ollama_base_url}/api/generate"
MODEL_NAME = settings.ollama_model


def ask_ollama(prompt: str) -> str:
    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "keep_alive": settings.ollama_keep_alive,
    }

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

    try:
        data = response.json()
    except ValueError:
        logger.error("Ollama returned invalid JSON.")
        raise RuntimeError("Ollama returned an invalid response.") from None

    if not isinstance(data, dict) or not isinstance(data.get("response"), str):
        logger.error("Ollama response did not contain generated text.")
        raise RuntimeError("Ollama returned an invalid response.")

    logger.info("Ollama generation completed successfully.")
    return data["response"]