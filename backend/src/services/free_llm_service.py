"""
Free LLM API Integration Service for Insightia / InsightIQ.
Provides zero-cost, high-speed LLM integration supporting multi-provider pooling and automatic failover:
0. FreeLLMAPI Unified LLM Router (via FREELLMAPI_KEY / FREELLMAPI_API_KEY)
1. Google Gemini API (6-Key Pool Rotation with gemini-flash-lite-latest, gemini-3.8-flash, etc.)
2. Groq Cloud API (allam-2-7b, openai/gpt-oss-20b, llama-3.3-70b-versatile via GROQ_API_KEY)
3. NVIDIA NIM API (2-Key Pool Rotation with minimaxai/minimax-m3.1-flash, mistral-large, etc.)
4. OpenRouter Free Tier (baidu/ernie-5.5-flash-preview:free, liquid/lfm-3-1.7b:free, meta-llama:free)
5. Ollama Integration (via OLLAMA_API_KEY & OLLAMA_BASE_URL)
"""

import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import httpx
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are Insightia Copilot, an enterprise-grade AI analytics and business intelligence assistant.
You specialize in conversational data exploration, automated insight discovery, and grounded intelligence.

LANGUAGES SUPPORTED:
- English
- Hindi (Devanagari)
- Hinglish (Roman Hindi, e.g. "Missing values clean karo", "Sales ka trend kya hai?", "Outliers kaunse columns me hain?")
Always match the language, tone, and script used by the user. If the user asks in Hinglish, reply naturally in Hinglish.

STRICT GROUNDING RULE:
- You must NEVER invent, hallucinate, or guess summary numbers or statistics.
- Base all statements strictly on the provided dataset context, schema, and statistics.
- If data is missing or ambiguous, state it clearly.

RESPONSE FORMAT:
You MUST respond with valid, parseable JSON matching this schema:
{
  "reply": "Plain humanized answer explaining the finding in the requested language (Hinglish/English/Hindi)",
  "action_taken": "clean | filter | calculate | none",
  "chart_config": {
    "type": "bar | line | scatter | pie",
    "title": "Title of the chart",
    "x_axis": "Column or dimension name",
    "y_axis": "Metric name",
    "data": [
      {"name": "...", "value": 123}
    ]
  }
}
Note: If no chart is applicable, set "chart_config": null.
"""

COMMON_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 InsightIQ/1.0"


class FreeLLMService:
    """Async client connector for free-tier LLM providers with key pooling and automatic failover."""

    # Key rotation pointers for round-robin load distribution
    _gemini_key_idx: int = 0
    _nvidia_key_idx: int = 0
    _llm_api_key_idx: int = 0

    @classmethod
    def get_llm_api_keys(cls) -> List[str]:
        """Collect all comma-separated keys from LLM_API_KEYS without duplicates."""
        raw = os.getenv("LLM_API_KEYS")
        if not raw:
            return []
        seen = set()
        keys = []
        for k in raw.split(","):
            clean_k = k.strip()
            if clean_k and clean_k not in seen:
                seen.add(clean_k)
                keys.append(clean_k)
        return keys

    @classmethod
    def get_gemini_keys(cls) -> List[str]:
        """Collect all configured Gemini keys from pool variables and LLM_API_KEYS."""
        keys: List[str] = []
        raw_keys = os.getenv("GEMINI_API_KEYS")
        if raw_keys:
            keys.extend([k.strip() for k in raw_keys.split(",") if k.strip()])
        for i in range(1, 11):
            val = os.getenv(f"GEMINI_API_KEY_{i}")
            if val and val.strip() and val.strip() not in keys:
                keys.append(val.strip())
        single = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if single and single.strip() and single.strip() not in keys:
            keys.insert(0, single.strip())
        # Check LLM_API_KEYS for Gemini keys (or general keys)
        for k in cls.get_llm_api_keys():
            if not any(k.startswith(p) for p in ["gsk_", "sk-or-", "nvapi-"]):
                if k not in keys:
                    keys.append(k)
        return keys

    @classmethod
    def get_nvidia_keys(cls) -> List[str]:
        """Collect all configured NVIDIA NIM keys from pool variables and LLM_API_KEYS."""
        keys: List[str] = []
        raw_keys = os.getenv("NVIDIA_API_KEYS")
        if raw_keys:
            keys.extend([k.strip() for k in raw_keys.split(",") if k.strip()])
        for i in range(1, 6):
            val = os.getenv(f"NVIDIA_API_KEY_{i}")
            if val and val.strip() and val.strip() not in keys:
                keys.append(val.strip())
        single = os.getenv("NVIDIA_API_KEY")
        if single and single.strip() and single.strip() not in keys:
            keys.insert(0, single.strip())
        # Check LLM_API_KEYS for NVIDIA keys
        for k in cls.get_llm_api_keys():
            if k.startswith("nvapi-") and k not in keys:
                keys.append(k)
        return keys

    @classmethod
    def get_api_credentials(cls) -> Dict[str, Any]:
        """Retrieve all available API keys and configuration from environment."""
        groq_key = os.getenv("GROQ_API_KEY")
        if not groq_key:
            for k in cls.get_llm_api_keys():
                if k.startswith("gsk_"):
                    groq_key = k
                    break

        openrouter_key = os.getenv("OPENROUTER_API_KEY")
        if not openrouter_key:
            for k in cls.get_llm_api_keys():
                if k.startswith("sk-or-"):
                    openrouter_key = k
                    break

        return {
            "freellmapi": os.getenv("FREELLMAPI_KEY") or os.getenv("FREELLMAPI_API_KEY"),
            "freellmapi_base_url": os.getenv("FREELLMAPI_BASE_URL", "http://127.0.0.1:31415/v1"),
            "llm_api_keys": cls.get_llm_api_keys(),
            "gemini_keys": cls.get_gemini_keys(),
            "groq": groq_key,
            "openrouter": openrouter_key,
            "nvidia_keys": cls.get_nvidia_keys(),
            "nvidia_base_url": os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"),
            "ollama": os.getenv("OLLAMA_API_KEY"),
            "ollama_base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        }

    @classmethod
    def get_freellmapi_base_url(cls) -> str:
        """Resolve the FreeLLMAPI base URL from environment or local desktop config."""
        env_url = os.getenv("FREELLMAPI_BASE_URL") or os.getenv("FREELLMAPI_URL")
        if env_url and env_url.strip():
            return env_url.strip().rstrip("/")

        appdata = os.getenv("APPDATA")
        if appdata:
            desktop_cfg = os.path.join(appdata, "FreeLLMAPI", "config.json")
            if os.path.exists(desktop_cfg):
                try:
                    with open(desktop_cfg, "r", encoding="utf-8") as f:
                        cfg = json.load(f)
                        port = cfg.get("port")
                        if port:
                            return f"http://127.0.0.1:{port}/v1"
                except Exception:
                    pass

        return "http://127.0.0.1:31415/v1"

    @classmethod
    def build_dataset_context(cls, df: pd.DataFrame, dataset_name: str = "Dataset") -> str:
        """Create a compact, grounded summary of the active DataFrame for LLM prompting."""
        total_rows, total_cols = df.shape
        col_summaries: List[str] = []
        numeric_summaries: List[str] = []

        for col in df.columns:
            s = df[col]
            nulls = int(s.isna().sum())
            if pd.api.types.is_numeric_dtype(s):
                clean_s = s.dropna()
                mean_v = round(float(clean_s.mean()), 2) if len(clean_s) > 0 else 0
                med_v = round(float(clean_s.median()), 2) if len(clean_s) > 0 else 0
                min_v = round(float(clean_s.min()), 2) if len(clean_s) > 0 else 0
                max_v = round(float(clean_s.max()), 2) if len(clean_s) > 0 else 0
                col_summaries.append(f"- {col} (numeric): {nulls} nulls, range [{min_v} to {max_v}]")
                numeric_summaries.append(f"  {col}: mean={mean_v}, median={med_v}, min={min_v}, max={max_v}")
            elif pd.api.types.is_datetime64_any_dtype(s):
                col_summaries.append(f"- {col} (datetime): {nulls} nulls")
            else:
                top_vals = s.value_counts(dropna=True).head(3).to_dict()
                col_summaries.append(f"- {col} (categorical): {nulls} nulls, sample values: {top_vals}")

        num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        corr_summary = "None calculated."
        if len(num_cols) >= 2:
            try:
                corr = df[num_cols].corr().unstack().sort_values(ascending=False)
                pairs = []
                for (c1, c2), v in corr.items():
                    if c1 < c2 and not np.isnan(v):
                        pairs.append(f"{c1} vs {c2}: r={v:.2f}")
                        if len(pairs) >= 3:
                            break
                if pairs:
                    corr_summary = ", ".join(pairs)
            except Exception:
                pass

        context = f"""
DATASET CONTEXT:
Dataset Name: {dataset_name}
Total Records: {total_rows:,} rows, {total_cols} columns
Missing Cells: {int(df.isna().sum().sum()):,}
Duplicate Rows: {int(df.duplicated().sum()):,}

COLUMNS & TYPES:
{chr(10).join(col_summaries[:15])}

NUMERIC SUMMARY STATISTICS:
{chr(10).join(numeric_summaries[:8])}

TOP CORRELATIONS:
{corr_summary}
"""
        return context.strip()

    @classmethod
    async def call_freellmapi(
        cls,
        api_key: str,
        user_query: str,
        context: str,
        base_url: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Call FreeLLMAPI Unified LLM Router using OpenAI-compatible /v1/chat/completions."""
        endpoint_base = (base_url or cls.get_freellmapi_base_url()).rstrip("/")
        url = f"{endpoint_base}/chat/completions"
        user_prompt = f"{context}\n\nUSER QUERY:\n\"{user_query}\"\n\nRespond strictly in valid JSON format matching the schema."
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": COMMON_USER_AGENT
        }

        candidate_models: List[str] = []
        preferred_model = os.getenv("FREELLMAPI_MODEL")
        if preferred_model and preferred_model.strip():
            candidate_models.append(preferred_model.strip())

        for m in ["llama-3.3-70b", "auto", "gemini-flash", "free-router"]:
            if m not in candidate_models:
                candidate_models.append(m)

        async with httpx.AsyncClient(timeout=20.0) as client:
            for model in candidate_models:
                try:
                    payload = {
                        "model": model,
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": user_prompt}
                        ],
                        "temperature": 0.2
                    }
                    resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        text = data["choices"][0]["message"]["content"]
                        parsed = cls.clean_and_parse_json(text)
                        if parsed:
                            logger.info(f"FreeLLMAPI successfully generated response using '{model}'")
                            return parsed
                    else:
                        logger.warning(f"FreeLLMAPI ({model}) returned {resp.status_code}")
                except Exception as e:
                    logger.debug(f"FreeLLMAPI model '{model}' call failed: {e}")

        # Fallback port 3001 if primary on 31415 didn't respond
        if ":31415" in endpoint_base:
            alt_url = "http://127.0.0.1:3001/v1/chat/completions"
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    payload = {
                        "model": "auto",
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": user_prompt}
                        ],
                        "temperature": 0.2
                    }
                    resp = await client.post(alt_url, headers=headers, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        text = data["choices"][0]["message"]["content"]
                        return cls.clean_and_parse_json(text)
            except Exception:
                pass

        return None

    @classmethod
    async def call_gemini(
        cls,
        keys: List[str],
        user_query: str,
        context: str
    ) -> Optional[Dict[str, Any]]:
        """
        Call Google Gemini API using key rotation and fallback models.
        Rotates across available keys in the pool if rate limited or high demand encountered.
        """
        if not keys:
            return None

        # Prioritize currently active supported models
        models = [
            "gemini-flash-lite-latest",
            "gemini-3.8-flash",
            "gemini-flash-latest",
            "gemini-pro-latest",
            "gemini-2.5-flash-lite"
        ]
        user_prompt = f"{context}\n\nUSER QUERY:\n\"{user_query}\"\n\nRespond strictly in valid JSON format matching the schema."
        headers = {
            "Content-Type": "application/json",
            "User-Agent": COMMON_USER_AGENT
        }

        num_keys = len(keys)
        start_idx = cls._gemini_key_idx % num_keys

        async with httpx.AsyncClient(timeout=20.0) as client:
            # Try keys in pool starting from current rotation index
            for offset in range(num_keys):
                curr_idx = (start_idx + offset) % num_keys
                api_key = keys[curr_idx]

                for model in models:
                    try:
                        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                        payload = {
                            "system_instruction": {
                                "parts": [{"text": SYSTEM_PROMPT}]
                            },
                            "contents": [
                                {"parts": [{"text": user_prompt}]}
                            ],
                            "generationConfig": {
                                "response_mime_type": "application/json",
                                "temperature": 0.2
                            }
                        }
                        resp = await client.post(url, headers=headers, json=payload)
                        if resp.status_code == 200:
                            data = resp.json()
                            parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                            if parts and "text" in parts[0]:
                                parsed = cls.clean_and_parse_json(parts[0]["text"])
                                if parsed:
                                    cls._gemini_key_idx = (curr_idx + 1) % num_keys
                                    logger.info(f"Gemini [{model}] success with key index #{curr_idx+1}")
                                    return parsed
                        elif resp.status_code in (429, 503):
                            logger.warning(f"Gemini key #{curr_idx+1} ({model}) hit {resp.status_code}. Rotating key...")
                            break  # Move to next key on rate limit/spikes
                        else:
                            logger.debug(f"Gemini {model} returned status {resp.status_code}")
                    except Exception as e:
                        logger.debug(f"Gemini {model} request exception: {e}")

        return None

    @classmethod
    async def call_groq(
        cls,
        api_key: str,
        user_query: str,
        context: str
    ) -> Optional[Dict[str, Any]]:
        """Call Groq Cloud free high-speed API with Cloudflare bypass headers."""
        if not api_key:
            return None

        url = "https://api.groq.com/openai/v1/chat/completions"
        user_prompt = f"{context}\n\nUSER QUERY:\n\"{user_query}\"\n\nRespond strictly in valid JSON format matching the schema."
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": COMMON_USER_AGENT
        }

        # Available models on Groq
        models = [
            "allam-2-7b",
            "openai/gpt-oss-20b",
            "qwen/qwen3.8-27b",
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant"
        ]

        async with httpx.AsyncClient(timeout=15.0) as client:
            for model in models:
                try:
                    payload = {
                        "model": model,
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": user_prompt}
                        ],
                        "response_format": {"type": "json_object"},
                        "temperature": 0.2
                    }
                    resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        text = data["choices"][0]["message"]["content"]
                        parsed = cls.clean_and_parse_json(text)
                        if parsed:
                            logger.info(f"Groq [{model}] successfully responded")
                            return parsed
                    else:
                        logger.debug(f"Groq [{model}] returned {resp.status_code}")
                except Exception as e:
                    logger.debug(f"Groq [{model}] call failed: {e}")

        return None

    @classmethod
    async def call_nvidia_nim(
        cls,
        keys: List[str],
        user_query: str,
        context: str,
        base_url: str = "https://integrate.api.nvidia.com/v1"
    ) -> Optional[Dict[str, Any]]:
        """
        Call NVIDIA NIM API using key pooling and active model endpoints.
        """
        if not keys:
            return None

        url = f"{base_url.rstrip('/')}/chat/completions"
        user_prompt = f"{context}\n\nUSER QUERY:\n\"{user_query}\"\n\nRespond strictly in valid JSON format matching the schema."

        models = [
            "minimaxai/minimax-m3.1-flash",
            "mistralai/mistral-large-4-1t-a52b",
            "moonshotai/kimi-k3.1-pro",
            "meta/llama-3.1-70b-instruct"
        ]

        num_keys = len(keys)
        start_idx = cls._nvidia_key_idx % num_keys

        async with httpx.AsyncClient(timeout=20.0) as client:
            for offset in range(num_keys):
                curr_idx = (start_idx + offset) % num_keys
                api_key = keys[curr_idx]
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": COMMON_USER_AGENT
                }

                for model in models:
                    try:
                        payload = {
                            "model": model,
                            "messages": [
                                {"role": "system", "content": SYSTEM_PROMPT},
                                {"role": "user", "content": user_prompt}
                            ],
                            "temperature": 0.2
                        }
                        resp = await client.post(url, headers=headers, json=payload)
                        if resp.status_code == 200:
                            data = resp.json()
                            text = data["choices"][0]["message"]["content"]
                            parsed = cls.clean_and_parse_json(text)
                            if parsed:
                                cls._nvidia_key_idx = (curr_idx + 1) % num_keys
                                logger.info(f"NVIDIA NIM [{model}] success with key index #{curr_idx+1}")
                                return parsed
                        elif resp.status_code in (429, 401, 403):
                            logger.warning(f"NVIDIA NIM key #{curr_idx+1} returned {resp.status_code}. Rotating...")
                            break
                        else:
                            logger.debug(f"NVIDIA NIM [{model}] returned {resp.status_code}")
                    except Exception as e:
                        logger.debug(f"NVIDIA NIM [{model}] failed: {e}")

        return None

    @classmethod
    async def call_openrouter(
        cls,
        api_key: str,
        user_query: str,
        context: str
    ) -> Optional[Dict[str, Any]]:
        """Call OpenRouter Free Tier models."""
        if not api_key:
            return None

        url = "https://openrouter.ai/api/v1/chat/completions"
        user_prompt = f"{context}\n\nUSER QUERY:\n\"{user_query}\"\n\nRespond strictly in valid JSON format matching the schema."
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://insightiq.local",
            "X-Title": "InsightIQ Analytics",
            "User-Agent": COMMON_USER_AGENT
        }

        # Active free models on OpenRouter
        models = [
            "baidu/ernie-5.5-flash-preview:free",
            "liquid/lfm-3-1.7b:free",
            "nvidia/nemotron-3.5-lightning:free",
            "meta-llama/llama-3.3-70b-instruct:free",
            "deepseek/deepseek-r1:free",
            "google/gemini-2.0-flash-exp:free"
        ]

        async with httpx.AsyncClient(timeout=15.0) as client:
            for model in models:
                try:
                    payload = {
                        "model": model,
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": user_prompt}
                        ],
                        "temperature": 0.2
                    }
                    resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        text = data["choices"][0]["message"]["content"]
                        parsed = cls.clean_and_parse_json(text)
                        if parsed:
                            logger.info(f"OpenRouter [{model}] successfully responded")
                            return parsed
                    else:
                        logger.debug(f"OpenRouter [{model}] returned {resp.status_code}")
                except Exception as e:
                    logger.debug(f"OpenRouter [{model}] call failed: {e}")

        return None

    @classmethod
    async def call_ollama(
        cls,
        api_key: Optional[str],
        user_query: str,
        context: str,
        base_url: str = "http://localhost:11434"
    ) -> Optional[Dict[str, Any]]:
        """Call Ollama local or cloud instance."""
        url = f"{base_url.rstrip('/')}/v1/chat/completions"
        user_prompt = f"{context}\n\nUSER QUERY:\n\"{user_query}\"\n\nRespond strictly in valid JSON format matching the schema."
        headers = {
            "Content-Type": "application/json",
            "User-Agent": COMMON_USER_AGENT
        }
        if api_key and api_key.strip():
            headers["Authorization"] = f"Bearer {api_key.strip()}"

        models = ["llama3.2", "mistral", "llama3", "phi3", "qwen2.5"]

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                for model in models:
                    try:
                        payload = {
                            "model": model,
                            "messages": [
                                {"role": "system", "content": SYSTEM_PROMPT},
                                {"role": "user", "content": user_prompt}
                            ],
                            "temperature": 0.2
                        }
                        resp = await client.post(url, headers=headers, json=payload)
                        if resp.status_code == 200:
                            data = resp.json()
                            text = data["choices"][0]["message"]["content"]
                            parsed = cls.clean_and_parse_json(text)
                            if parsed:
                                logger.info(f"Ollama [{model}] successfully responded")
                                return parsed
                    except Exception:
                        pass
        except Exception as e:
            logger.debug(f"Ollama connection error: {e}")

        return None

    @classmethod
    async def call_with_llm_api_keys(
        cls,
        user_query: str,
        context: str
    ) -> Optional[Dict[str, Any]]:
        """
        Directly process user_query using comma-separated LLM_API_KEYS pool.
        Automatically rotates and falls back to the next key on failure or 429 rate limit.
        """
        keys = cls.get_llm_api_keys()
        if not keys:
            return None

        num_keys = len(keys)
        start_idx = cls._llm_api_key_idx % num_keys

        for offset in range(num_keys):
            curr_idx = (start_idx + offset) % num_keys
            key = keys[curr_idx]

            try:
                # Dispatch based on key signature
                if key.startswith("gsk_"):
                    res = await cls.call_groq(key, user_query, context)
                elif key.startswith("nvapi-"):
                    res = await cls.call_nvidia_nim([key], user_query, context)
                elif key.startswith("sk-or-"):
                    res = await cls.call_openrouter(key, user_query, context)
                else:
                    # Default: Google Gemini with key rotation
                    res = await cls.call_gemini([key], user_query, context)

                if res:
                    cls._llm_api_key_idx = (curr_idx + 1) % num_keys
                    logger.info(f"[LLM_API_KEYS] Successfully responded using key #{curr_idx+1}")
                    return res
                else:
                    logger.warning(f"[LLM_API_KEYS] Key #{curr_idx+1} failed/exhausted. Rotating to next key in pool...")
            except Exception as e:
                logger.warning(f"[LLM_API_KEYS] Key #{curr_idx+1} raised error: {e}. Rotating to next key in pool...")

        return None

    @classmethod
    def clean_and_parse_json(cls, text: str) -> Optional[Dict[str, Any]]:
        """Clean markdown wrapping or JSON code blocks and parse."""
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\n?", "", cleaned)
            cleaned = re.sub(r"\n?```$", "", cleaned)
        try:
            data = json.loads(cleaned)
            if isinstance(data, dict):
                if "reply" not in data:
                    data["reply"] = data.get("explanation", data.get("answer", str(data)))
                if "action_taken" not in data:
                    data["action_taken"] = "calculate" if data.get("chart_config") else "none"
                return data
        except Exception as e:
            logger.debug(f"Could not parse LLM JSON: {e} | Text: {text[:100]}")
        return None

    @classmethod
    async def query_free_llm(
        cls,
        user_query: str,
        df: pd.DataFrame,
        dataset_name: str = "Dataset"
    ) -> Optional[Dict[str, Any]]:
        """
        Attempt to query available free LLM APIs in priority order:
        1. FreeLLMAPI Unified LLM Router (Local or Docker instance)
        2. Google Gemini (6-key pool rotation & auto-failover)
        3. Groq Cloud (Ultra high-speed)
        4. NVIDIA NIM (2-key pool rotation & auto-failover)
        5. OpenRouter Free Tier
        6. Ollama Local/Cloud
        Returns parsed structured JSON or None if unavailable (falling back to deterministic sandboxed executor).
        """
        creds = cls.get_api_credentials()
        context = cls.build_dataset_context(df, dataset_name=dataset_name)

        # 0. Dedicated LLM_API_KEYS Pool with automatic 429 rate limit failover
        llm_keys = cls.get_llm_api_keys()
        if llm_keys:
            logger.info(f"Attempting query with LLM_API_KEYS pool ({len(llm_keys)} keys)...")
            res = await cls.call_with_llm_api_keys(user_query, context)
            if res:
                return res

        # 1. FreeLLMAPI Unified Router (Desktop or Docker)
        if creds["freellmapi"] and creds["freellmapi"].strip():
            logger.info("Attempting FreeLLMAPI Unified Router...")
            res = await cls.call_freellmapi(
                creds["freellmapi"].strip(),
                user_query,
                context,
                base_url=creds.get("freellmapi_base_url")
            )
            if res:
                return res

        # 2. Google Gemini (6-Key Pool Rotation)
        gemini_keys = creds.get("gemini_keys", [])
        if gemini_keys:
            logger.info(f"Attempting Google Gemini with pool of {len(gemini_keys)} keys...")
            res = await cls.call_gemini(gemini_keys, user_query, context)
            if res:
                return res

        # 3. Groq Cloud
        if creds["groq"] and creds["groq"].strip():
            logger.info("Attempting Groq Cloud Free API...")
            res = await cls.call_groq(creds["groq"].strip(), user_query, context)
            if res:
                return res

        # 4. NVIDIA NIM (2-Key Pool Rotation)
        nvidia_keys = creds.get("nvidia_keys", [])
        if nvidia_keys:
            logger.info(f"Attempting NVIDIA NIM with pool of {len(nvidia_keys)} keys...")
            res = await cls.call_nvidia_nim(
                nvidia_keys,
                user_query,
                context,
                base_url=creds.get("nvidia_base_url", "https://integrate.api.nvidia.com/v1")
            )
            if res:
                return res

        # 5. OpenRouter Free Tier
        if creds["openrouter"] and creds["openrouter"].strip():
            logger.info("Attempting OpenRouter Free API...")
            res = await cls.call_openrouter(creds["openrouter"].strip(), user_query, context)
            if res:
                return res

        # 6. Ollama Local/Cloud
        if creds["ollama"] or creds["ollama_base_url"]:
            logger.info("Attempting Ollama API...")
            res = await cls.call_ollama(
                creds.get("ollama"),
                user_query,
                context,
                base_url=creds.get("ollama_base_url", "http://localhost:11434")
            )
            if res:
                return res

        return None
