#!/usr/bin/env python3
"""
Wrapper for cloud API and local vLLM models.
This module provides a unified interface for calling both Cloud API and local vLLM models.
"""
import os
import json
import time
import requests
import traceback
from enum import Enum
from openai import OpenAI


# Model name mapping for Cloud API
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

# vLLM model configuration
VLLM_CONFIG = {
    "base_url": "http://localhost:8080/v1",
    "api_key": "dummy-token"
}

# Get API key from environment
API_KEY = os.environ.get("API_KEY", "")


class Models(Enum):
    """Model enumeration for easy reference"""
    # Cloud API models - Claude
    CLAUDE_OPUS_4_6 = "claude-opus-4.6"
    CLAUDE_OPUS_4_1 = "claude-opus-4.1"
    CLAUDE_OPUS_4 = "claude-opus-4"
    CLAUDE_SONNET_4_5 = "claude-sonnet-4.5"
    CLAUDE_SONNET_4 = "claude-sonnet-4"
    CLAUDE_4_5_HAIKU = "claude-4-5-haiku"
    CLAUDE_3_5_HAIKU = "claude-3-5-haiku"
    CLAUDE_3_7_SONNET = "claude-3-7-sonnet"

    # Cloud API models - Other providers
    QWEN3_CODER_480B = "qwen3-coder-480b-a35b"
    QWEN_235B = "qwen-235b"
    GPT_OSS_120B = "gpt-oss-120b"
    DEEPSEEK_R1 = "deepseek-r1"
    DEEPSEEK_V3 = "deepseek_v3"
    GLM_4_7 = "glm-4.7"
    KIMI_K2 = "kimi-k2"
    MISTRAL_LARGE = "msitral-large-2407"

    # vLLM local models
    LLAMA_3_1_70B = "Llama-3.1-70B-Instruct"


def is_api_model(model_name):
    """Check if a model should use Cloud API"""
    return model_name in API_MODEL_MAPPING


def cloud_api_request(
    prompt,
    model_id,
    api_key=None,
    max_tokens=4096,
    temperature=0,
    retries=10,
    initial_retry_delay=60,
):
    """
    Make a request to Cloud API with retry logic.
    """
    if api_key is None:
        api_key = API_KEY

    if not api_key:
        raise ValueError("API key not found. Set API_KEY environment variable.")

    url = f"YOUR_API_ENDPOINT/model/{model_id}/invoke"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    # Build payload based on model type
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
        # Default format for other models (Qwen, Llama, etc.)
        payload = {
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

    retry_delay = initial_retry_delay

    for attempt in range(retries):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=60)

            if response.status_code == 200:
                result = response.json()

                # Extract content based on model type
                if "anthropic" in model_id:
                    return result["content"][0]["text"]
                elif "openai" in model_id:
                    return result["choices"][0]["message"]["content"]
                else:
                    # Try different response formats
                    if "content" in result:
                        return result["content"][0]["text"]
                    elif "choices" in result:
                        return result["choices"][0]["message"]["content"]
                    else:
                        return str(result)

            # Handle retryable errors
            elif response.status_code in [429, 500, 503]:
                error_message = (
                    f"Retryable error {response.status_code}: {response.text}"
                )
            else:
                # Non-retryable error
                error_message = f"Error {response.status_code}: {response.text}"
                print(f"Non-retryable error on attempt {attempt + 1}: {error_message}")
                return f"Error: {error_message}"

            # Retry logic for retryable errors
            if attempt < retries - 1:
                print(f"Attempt {attempt + 1}/{retries} failed: {error_message}")
                print(f"Retrying in {retry_delay} seconds...")
                time.sleep(retry_delay)
                retry_delay *= 1.5  # Exponential backoff
            else:
                print(f"Max retries reached. Final error: {error_message}")
                return f"Error: Max retries exceeded - {error_message}"

        except requests.exceptions.Timeout:
            error_message = "Request timeout"
            if attempt < retries - 1:
                print(
                    f"Timeout on attempt {attempt + 1}/{retries}. Retrying in {retry_delay} seconds..."
                )
                time.sleep(retry_delay)
                retry_delay *= 1.5
            else:
                print(f"Max retries reached after timeout.")
                return f"Error: {error_message}"

        except Exception as e:
            error_message = f"Unexpected error: {type(e).__name__} - {str(e)}"
            print(f"Error on attempt {attempt + 1}/{retries}: {error_message}")
            traceback.print_exc()

            if attempt < retries - 1:
                print(f"Retrying in {retry_delay} seconds...")
                time.sleep(retry_delay)
                retry_delay *= 1.5
            else:
                print(f"Max retries reached.")
                return f"Error: {error_message}"

    return "Error: Max retries exceeded"


def vllm_api_request(
    prompt,
    model_name,
    max_tokens=4096,
    temperature=0,
    retries=10,
):
    """
    Make a request to local vLLM API.
    """
    client = OpenAI(
        base_url=VLLM_CONFIG["base_url"],
        api_key=VLLM_CONFIG["api_key"]
    )

    for attempt in range(retries):
        try:
            completion = client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return completion.choices[0].message.content
        except Exception as e:
            print(f"vLLM API request failed (attempt {attempt + 1}/{retries}): {e}")
            if attempt < retries - 1:
                time.sleep(5)
            else:
                return f"Error: vLLM API request failed after {retries} attempts - {str(e)}"


def call_model(
    model,
    prompt_content,
    max_retries=10,
    max_tokens=4096,
    temperature=0,
):
    """
    Unified interface to call either Cloud API or local vLLM model.

    Args:
        model: Model name (string or Models enum)
        prompt_content: Prompt string
        max_retries: Maximum number of retries
        max_tokens: Maximum tokens in response
        temperature: Temperature for generation

    Returns:
        Response text from the model
    """
    # Convert Models enum to string if needed
    if isinstance(model, Models):
        model = model.value

    # Check if model should use Cloud API
    if is_api_model(model):
        model_id = API_MODEL_MAPPING[model]
        print(f"Using Cloud API for model: {model} -> {model_id}")
        return cloud_api_request(
            prompt=prompt_content,
            model_id=model_id,
            max_tokens=max_tokens,
            temperature=temperature,
            retries=max_retries,
        )
    else:
        # Use local vLLM
        print(f"Using local vLLM for model: {model}")
        return vllm_api_request(
            prompt=prompt_content,
            model_name=model,
            max_tokens=max_tokens,
            temperature=temperature,
            retries=max_retries,
        )
