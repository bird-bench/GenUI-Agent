"""OpenAI-compatible endpoint adapter for the three model roles."""
import os

import config


def call_model(model, prompt_content, max_retries=config.REQUEST_ATTEMPTS - 1, role="tool"):
    if role not in config.TEMPERATURE:
        raise ValueError(f"Unknown model role: {role}")
    if not model:
        raise ValueError("A served model name is required")
    prefix = role.upper()
    base_url = os.environ.get(f"{prefix}_BASE_URL") or os.environ.get("OPENAI_BASE_URL")
    api_key = os.environ.get(f"{prefix}_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not base_url or not api_key:
        raise ValueError(f"Set {prefix}_BASE_URL and {prefix}_API_KEY (or OPENAI_BASE_URL / OPENAI_API_KEY)")
    from openai import OpenAI
    with OpenAI(base_url=base_url, api_key=api_key, max_retries=max_retries,
                timeout=config.REQUEST_TIMEOUT_S) as client:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt_content}],
            max_tokens=config.MAX_OUTPUT_TOKENS,
            **config.sampling(role),
        )
    content = response.choices[0].message.content
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("Model endpoint returned no text")
    return content
