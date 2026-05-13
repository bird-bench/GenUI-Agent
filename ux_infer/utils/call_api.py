# utils/call_api.py
import json
import time
import threading
import concurrent.futures
import os
import requests
from enum import Enum
from openai import OpenAI

MODEL_CONFIG = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "api_key": "your-openai-api-key"
    },
    "vllm": {
        "base_url": "http://localhost:8080/v1",
        "api_key": "dummy-token"
    },
    "vllm_code": {
        "base_url": "http://localhost:8082/v1",
        "api_key": "dummy-token"
    },
    "vllm_slm": {
        "base_url": "http://localhost:8081/v1",
        "api_key": "dummy-token"
    },
    "vllm_base": {
        "base_url": "http://localhost:8083/v1",
        "api_key": "dummy-token"
    },
    "cloud_api": {
        "base_url": "your-cloud-api-url",
        "api_key": os.environ.get("API_KEY", "")
    }
}

# Cloud API model name to model ID mapping
API_MODEL_MAPPING = {
    "claude-opus-4": "us.anthropic.claude-opus-4-20250514-v1:0",
    "claude-opus-4.1": "us.anthropic.claude-opus-4-1-20250805-v1:0",
     "claude-opus-4.6": "us.anthropic.claude-opus-4-6-v1",
    "claude-sonnet-4": "us.anthropic.claude-sonnet-4-20250514-v1:0",
    "claude-sonnet-4.5": "us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    
    "claude-3-7-sonnet": "us.anthropic.claude-3-7-sonnet-20250219-v1:0",
    "claude-3-5-haiku": "us.anthropic.claude-3-5-haiku-20241022-v1:0",
    "claude-4-5-haiku": "us.anthropic.claude-haiku-4-5-20251001-v1:0",
    "gpt-oss-120b": "openai.gpt-oss-120b-1:0",
    "qwen-235b": "qwen.qwen3-235b-a22b-2507-v1:0",
    "llama-3-1-70b": "meta.llama3-1-70b-instruct-v1:0",
    "qwen3-coder-480b-a35b": "qwen.qwen3-coder-480b-a35b-v1:0",
    "deepseek_v3": "deepseek.v3-v1:0",
    "msitral-large-2407": "mistral.mistral-large-2407-v1:0", 
    "deepseek-r1": "us.deepseek.r1-v1:0",  
    "glm-4.7":"zai.glm-4.7",
    "kimi-k2":"moonshot.kimi-k2-thinking"
}
def api_request_openai(messages, model_name, client, **kwargs):
    try:
        completion = client.chat.completions.create(
            model=model_name,
            messages=messages,
            temperature=kwargs.get("temperature", 0),
            max_tokens=kwargs.get("max_tokens", 4096),
            top_p=kwargs.get("top_p", 1),
            frequency_penalty=kwargs.get("frequency_penalty", 0),
            presence_penalty=kwargs.get("presence_penalty", 0),
            stop=kwargs.get("stop", None),
        )
        content = completion.choices[0].message.content
        token_usage = {
            "completion_tokens": completion.usage.completion_tokens,
            "prompt_tokens": completion.usage.prompt_tokens,
            "total_tokens": completion.usage.total_tokens,
        }
        return content, token_usage
    except Exception as e:
        raise RuntimeError(f"OpenAI API request failed: {e}") from e

def api_request_cloud(messages, model_name, **kwargs):
    """
    Make a request to Cloud API.

    Args:
        messages: List of message dicts with 'role' and 'content'
        model_name: Cloud API model name (e.g., 'claude-sonnet-4')
        **kwargs: Additional parameters (temperature, max_tokens, etc.)

    Returns:
        tuple: (content_string, token_usage_dict)
    """
    # Get model ID from mapping
    model_id = API_MODEL_MAPPING.get(model_name)
    if not model_id:
        raise ValueError(f"Unknown Cloud API model: {model_name}. Available: {list(API_MODEL_MAPPING.keys())}")

    # Get API key from config
    cloud_api_key = MODEL_CONFIG["cloud_api"]["api_key"]
    if not cloud_api_key:
        raise ValueError("API_KEY environment variable not set")

    # Build URL
    base_url = MODEL_CONFIG["cloud_api"]["base_url"]
    url = f"{base_url}/model/{model_id}/invoke"

    # Prepare headers
    headers = {
        "Authorization": f"Bearer {cloud_api_key}",
        "Content-Type": "application/json",
    }

    # Extract prompt from messages
    if not messages or "content" not in messages[0]:
        raise ValueError("Invalid message format for Cloud API")
    prompt = messages[0]["content"]

    # Build payload based on model type
    max_tokens = kwargs.get("max_tokens", 4096)
    temperature = kwargs.get("temperature", 0)

    if "anthropic" in model_id:
        payload = {
            "anthropic_version": "2023-05-31",
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
    elif "openai" in model_id:
        payload = {
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
    else:
        # Default format for Qwen, Llama, etc.
        payload = {
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

    # Make request with retry logic
    max_retries = 10
    retry_delay = 1

    for attempt in range(max_retries):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=120)

            if response.status_code == 200:
                result = response.json()

                # Extract content based on model type
                if "anthropic" in model_id:
                    content = result["content"][0]["text"]
                    token_usage = {
                        "prompt_tokens": result.get("usage", {}).get("input_tokens", 0),
                        "completion_tokens": result.get("usage", {}).get("output_tokens", 0),
                        "total_tokens": result.get("usage", {}).get("input_tokens", 0) + result.get("usage", {}).get("output_tokens", 0),
                    }
                elif "openai" in model_id:
                    content = result["choices"][0]["message"]["content"]
                    token_usage = result.get("usage", {})
                else:
                    # Try different response formats
                    if "content" in result:
                        content = result["content"][0]["text"]
                    elif "choices" in result:
                        content = result["choices"][0]["message"]["content"]
                    else:
                        content = str(result)
                    token_usage = result.get("usage", {})

                return content, token_usage

            # Handle retryable errors
            elif response.status_code in [429, 500, 503]:
                if attempt < max_retries - 1:
                    print(f"Cloud API error {response.status_code}, retrying in {retry_delay}s... (attempt {attempt+1}/{max_retries})")
                    time.sleep(retry_delay)
                    retry_delay = min(retry_delay * 2, 60)
                    continue
                else:
                    raise RuntimeError(f"Cloud API error {response.status_code}: {response.text}")
            else:
                # Non-retryable error
                raise RuntimeError(f"Cloud API error {response.status_code}: {response.text}")

        except requests.exceptions.Timeout:
            if attempt < max_retries - 1:
                print(f"Cloud API timeout, retrying in {retry_delay}s... (attempt {attempt+1}/{max_retries})")
                time.sleep(retry_delay)
                retry_delay = min(retry_delay * 2, 60)
                continue
            else:
                raise RuntimeError("Cloud API request timeout")

        except Exception as e:
            if attempt < max_retries - 1:
                print(f"Cloud API error: {e}, retrying in {retry_delay}s... (attempt {attempt+1}/{max_retries})")
                time.sleep(retry_delay)
                retry_delay = min(retry_delay * 2, 60)
                continue
            else:
                raise RuntimeError(f"Cloud API request failed: {e}") from e

    raise RuntimeError("Cloud API request failed after all retries")

def call_api_model(
    messages,
    model_name,
    temperature=0,
    max_tokens=4096,
    top_p=1,
    frequency_penalty=0,
    presence_penalty=0,
    stop=None,
    return_format="",
):
    kwargs = {
        "temperature": temperature,
        "max_tokens": max_tokens,
        "top_p": top_p,
        "frequency_penalty": frequency_penalty,
        "presence_penalty": presence_penalty,
        "stop": stop,
    }
    if model_name in ["gpt-4", "gpt-4-turbo", "gpt-3.5-turbo", "gpt-4o"]:
        client = OpenAI(
            base_url=MODEL_CONFIG["openai"]["base_url"],
            api_key=MODEL_CONFIG["openai"]["api_key"],
        )
        return api_request_openai(messages, model_name, client, **kwargs)
    elif model_name in API_MODEL_MAPPING:
        # Cloud API models (Claude, Qwen, etc.)
        return api_request_cloud(messages, model_name, **kwargs)
    elif model_name not in API_MODEL_MAPPING and model_name not in ["Qwen2.5-14B-Instruct", "hf_model"] and not model_name.startswith("global"):
        client = OpenAI(
            base_url=MODEL_CONFIG["vllm_code"]["base_url"],
            api_key=MODEL_CONFIG["vllm_code"]["api_key"],
        )
        return api_request_openai(messages, model_name, client, **kwargs)
    elif model_name.startswith("global") or model_name in ["Qwen2.5-14B-Instruct","hf_model"]:
        client = OpenAI(
            base_url=MODEL_CONFIG["vllm_slm"]["base_url"],
            api_key=MODEL_CONFIG["vllm_slm"]["api_key"],
        )
        return api_request_openai(messages, model_name, client, **kwargs)
    elif model_name in ["Qwen2.5-7B-Instruct"]:
        client = OpenAI(
            base_url=MODEL_CONFIG["vllm_slm"]["base_url"],
            api_key=MODEL_CONFIG["vllm_slm"]["api_key"],
        )
        return api_request_openai(messages, model_name, client, **kwargs)
    else:
        client = OpenAI(
            base_url=MODEL_CONFIG["vllm"]["base_url"],
            api_key=MODEL_CONFIG["vllm"]["api_key"],
        )
        return api_request_openai(messages, model_name, client, **kwargs)



class Models(Enum):
    # Used by downstream argparse/enum usage.
    GPT_4 = "gpt-4"
    GPT_4_32K = "gpt-4-32k"
    GPT_4_1 = "gpt-4.1"
    O3_MINI = "o3-mini"
    MODEL_ROUTER = "model-router"
    SORA = "sora"
    GPT_35_TURBO = "gpt-35-turbo"
    DALL_E_3 = "dall-e-3"
    TEXT_EMBEDDING_ADA_002 = "text-embedding-ada-002"
    GPT_4O = "gpt-4o"
    TEXT_EMBEDDING_3_LARGE = "text-embedding-3-large"
    GPT_4O_MINI = "gpt-4o-mini"
    O1_MINI = "o1-mini"
    GPT_4_5_PREVIEW = "gpt-4.5-preview"
    COMPUTER_USE_PREVIEW = "computer-use-preview"
    GPT_4_1_NANO = "gpt-4.1-nano"
    GPT_4_1_MINI = "gpt-4.1-mini"
    O4_MINI = "o4-mini"
    GPT_5 = "gpt-5_2025-08-07"
    GPT_5_MINI = "gpt-5-mini_2025-08-07"
    GPT_5_NANO = "gpt-5-nano_2025-08-07"
    GPT_5_CHAT = "gpt-5-chat_2025-08-07"
    O3 = "o3"
    O1 = "o1"
    GPT_IMAGE_1 = "gpt-image-1"
    # Extra passthrough entry for arbitrary string model names (e.g., Qwen2.5...).
    RAW = "RAW"
    QWEN_2_5_CODER_32B_INSTRUCT = "Qwen2.5-Coder-32B-Instruct"
    QWEN_2_5_CODER_14B_INSTRUCT = "Qwen2.5-Coder-14B-Instruct"
    CLAUDE_SONNET_4 = "claude-sonnet-4"
    Llama_3_1_70B_Instruct = "Llama-3.1-70B-Instruct"

def _to_model_name(model) -> str:
    """
    Backward-compatible signature: supports both enum and raw string model names
    (for example, 'Qwen2.5-Coder-32B-Instruct').
    """
    if isinstance(model, Models):
        if model == Models.RAW:
            raise ValueError("Models.RAW requires a string model name; got enum RAW without payload.")
        return model.value
    # String passthrough.
    return str(model)

def call_model(model: Models, prompt_content: str, max_retries: int = 10, initial_retry_delay: int = 10) -> str:
    """
    Input an enum model and plain-text prompt, returning a string result.
    Internally calls call_api_model(messages, model_name, ...).
    """
    model_name = _to_model_name(model)
    messages = [{"role": "user", "content": prompt_content}]

    attempt = 0
    delay = initial_retry_delay
    while True:
        try:
            content, _usage = call_api_model(
                messages=messages,
                model_name=model_name,
                temperature=0,
                max_tokens=12000
            )
            return content
        except Exception as e:
            attempt += 1
            if attempt > max_retries:
                raise
            print(f"Model: {model_name} Error: {e}. Retrying in {delay} seconds... (Attempt {attempt}/{max_retries})")
            time.sleep(delay)
            delay = min(delay * 2, 120)

def call_model_parallel(model: Models, prompt_contents: list, num_threads: int = 1,
                        max_retries: int = 10, initial_retry_delay: int = 30) -> list:
    """
    Parallel version.
    Calls the single-call API for each prompt to keep behavior consistent,
    including retry backoff and progress logging.
    """
    model_name = _to_model_name(model)
    progress_lock = threading.Lock()
    processed_count = 0
    total_count = len(prompt_contents)

    def process_prompt(prompt_content: str):
        nonlocal processed_count
        result = call_model(model_name, prompt_content, max_retries=max_retries, initial_retry_delay=initial_retry_delay)
        with progress_lock:
            processed_count += 1
            print(f"Processed {processed_count}/{total_count} prompts")
        return result

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=num_threads) as executor:
        futures = [executor.submit(process_prompt, p) for p in prompt_contents]
        for fut in concurrent.futures.as_completed(futures):
            try:
                results.append(fut.result())
            except Exception as e:
                print(f"Error in thread: {e}")
                results.append(f"ERROR: {e}")
    return results

# Optional quick self-test.
if __name__ == "__main__":
    test_prompt = "Say hi in one short sentence."
    try:
        print("=== single call ===")
        print(call_model("Qwen2.5-Coder-1.5B-Instruct", test_prompt))
        print("=== parallel call ===")
        outs = call_model_parallel("Qwen2.5-Coder-1.5B-Instruct", [test_prompt]*3, num_threads=3)
        print(outs)
    except Exception as e:
        print("Self-test error:", e)
