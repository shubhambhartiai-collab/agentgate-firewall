import os
import re
from typing import Optional, Tuple, List
import streamlit as st
from google import genai
from google.genai import types

# Backup priority list if live discovery is restricted
FALLBACK_MODEL_PRIORITY: List[str] = [
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.4-flash",
    "gemini-3.3-flash",
    "gemini-3.2-flash",
    "gemini-3.1-flash",
    "gemini-3.1-flash-lite",
    "gemini-3.0-flash",
]

EXCLUDED_KEYWORDS = (
    "embedding",
    "tts",
    "imagen",
    "veo",
    "lyria",
    "audio",
    "whisper",
    "aqa",
)


def resolve_api_key(custom_api_key: Optional[str] = None) -> Optional[str]:
    if custom_api_key and custom_api_key.strip():
        return custom_api_key.strip()

    try:
        secret_key = st.secrets.get("GEMINI_API_KEY", None)
        if secret_key and str(secret_key).strip():
            return str(secret_key).strip()
    except Exception:
        pass

    env_key = os.getenv("GEMINI_API_KEY")
    if env_key and env_key.strip():
        return env_key.strip()

    return None


def get_client(custom_api_key: Optional[str] = None) -> genai.Client:
    api_key = resolve_api_key(custom_api_key)
    if not api_key:
        raise ValueError(
            "No Gemini API key found. Add GEMINI_API_KEY to .streamlit/secrets.toml "
            "or enter your own key in the sidebar."
        )
    return genai.Client(api_key=api_key)


def _model_sort_key(model_name: str):
    """Sort Gemini models newest-first, preferring fast flash models."""
    match = re.search(r"gemini-(\d+)(?:\.(\d+))?", model_name)
    major = int(match.group(1)) if match else 0
    minor = int(match.group(2)) if match and match.group(2) else 0
    is_flash = 1 if "flash" in model_name else 0
    is_not_preview = 0 if any(k in model_name for k in ("exp", "preview")) else 1
    return (major, minor, is_flash, is_not_preview, model_name)


@st.cache_data(ttl=600, show_spinner=False)
def _fetch_live_models_cached(api_key: str) -> List[str]:
    """Fetch all usable text-generation Gemini models from Google API (cached 10 min)."""
    discovered: List[str] = []
    try:
        client = genai.Client(api_key=api_key)
        for m in client.models.list():
            name = (getattr(m, "name", "") or "").replace("models/", "").strip()
            if not name.startswith("gemini-"):
                continue
            if any(bad in name.lower() for bad in EXCLUDED_KEYWORDS):
                continue
            # Prefer Gemini 3+ and future versions (4.x, etc.)
            match = re.search(r"gemini-(\d+)", name)
            major = int(match.group(1)) if match else 0
            if major >= 3 and name not in discovered:
                discovered.append(name)
        discovered.sort(key=_model_sort_key, reverse=True)
    except Exception:
        pass
    return discovered


def generate_with_fallback(
    prompt: str,
    system_instruction: Optional[str] = None,
    custom_api_key: Optional[str] = None,
    temperature: float = 0.2,
    json_mode: bool = True,
    models: Optional[List[str]] = None,
) -> Tuple[str, str]:
    """
    Automatically tries the newest available Gemini 3+/4+ models one by one.
    If any model fails (rate limit, 404, quota, deprecated), seamlessly switches to the next.
    """
    api_key = resolve_api_key(custom_api_key)
    if not api_key:
        raise ValueError(
            "No Gemini API key found. Add GEMINI_API_KEY to .streamlit/secrets.toml "
            "or enter your own key in the sidebar."
        )

    client = genai.Client(api_key=api_key)

    # Build deduplicated auto-priority queue: live latest models first, then backup list
    candidate_models: List[str] = []
    if models:
        candidate_models.extend(models)
    else:
        for m in _fetch_live_models_cached(api_key):
            if m not in candidate_models:
                candidate_models.append(m)
        for m in FALLBACK_MODEL_PRIORITY:
            if m not in candidate_models:
                candidate_models.append(m)

    config_kwargs = {"temperature": temperature}
    if system_instruction:
        config_kwargs["system_instruction"] = system_instruction
    if json_mode:
        config_kwargs["response_mime_type"] = "application/json"

    config = types.GenerateContentConfig(**config_kwargs)

    last_error = None
    for model_name in candidate_models:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=config,
            )
            text = (response.text or "").strip()
            if text:
                return text, model_name
        except Exception as exc:
            last_error = exc
            continue

    raise RuntimeError(f"All discovered Gemini models failed. Last error: {last_error}")