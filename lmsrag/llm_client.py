"""Layer 5 LLM backends owned by the lmsrag package."""
from __future__ import annotations

import json
import os
import threading
import time
from typing import Any
from urllib import error, request

os.environ.setdefault("USE_TF", "0")

from lmsrag import config

_models: dict[str, tuple[Any, Any]] = {}
_groq_client: Any = None
_last_groq_request = 0.0

# HTTP statuses worth another try: timeout, rate limit, provider down or overloaded.
_OPENROUTER_RETRY = {408, 409, 425, 429, 500, 502, 503, 504, 520, 522, 524, 529}


class BudgetExceeded(RuntimeError):
    """This process has spent its OpenRouter cap; no further request is sent."""


class CostMeter:
    """USD spent through OpenRouter in this process (``usage.cost`` of every response), with an optional cap.

    The cap is checked before each request, so with several workers the spend can pass it by the requests already
    in flight (each well under a cent here).
    """

    def __init__(self, cap: float | None = None):
        self.cap, self.spent, self.calls = cap, 0.0, 0
        self._lock = threading.Lock()

    def check(self) -> None:
        with self._lock:
            if self.cap is not None and self.spent >= self.cap:
                raise BudgetExceeded(f"OpenRouter spend {self.spent:.4f} USD reached the cap of {self.cap:.2f} USD")

    def add(self, cost: float) -> None:
        with self._lock:
            self.spent += float(cost)
            self.calls += 1


COST = CostMeter(float(config.OPENROUTER_BUDGET_USD) if config.OPENROUTER_BUDGET_USD.strip() else None)


def _retry_after(value: str | None, default: float) -> float:
    try:
        return min(max(float(value), 0.5), 120.0) if value else default
    except ValueError:
        return default


def _http_error_text(exc: error.HTTPError) -> str:
    try:
        body = json.loads(exc.read().decode("utf-8"))
        err = body.get("error", body)
        return str(err.get("message", err) if isinstance(err, dict) else err)[:500]
    except Exception:
        return exc.reason if isinstance(exc.reason, str) else str(exc.code)


def openrouter_chat(prompt: str, *, model: str, options: dict[str, Any] | None = None,
                    json_schema: dict[str, Any] | str | None = None, reasoning: dict[str, Any] | None = None,
                    provider: dict[str, Any] | None = None, timeout: float = 300.0, attempts: int = 6,
                    api_key: str | None = None, meter: CostMeter | None = None) -> dict[str, Any]:
    """One non-streaming chat completion through OpenRouter, in the shape of an Ollama ``/api/chat`` response.

    ``options`` takes the Ollama names: ``temperature``, ``top_p``, ``seed`` and ``num_predict`` (or ``max_tokens``);
    ``num_ctx`` is ignored. ``json_schema`` is sent as a strict ``json_schema`` response format (a string such as
    ``"json"`` asks for any JSON object). ``reasoning`` and ``provider`` go to OpenRouter unchanged, e.g.
    ``{"enabled": False}`` and ``{"only": ["deepinfra"], "quantizations": ["fp8"], "sort": "price"}``.

    The result has ``message.content`` (and ``message.reasoning`` when the model returned any), the token counts as
    ``prompt_eval_count`` / ``eval_count``, the wall time in ns as ``total_duration``, ``done_reason`` ("length" when
    cut at the token limit), plus ``cost`` (USD), ``reasoning_tokens``, ``provider`` and ``generation_id``.
    Timeouts, rate limits and provider errors are retried with backoff (``Retry-After`` honoured); a request error
    (bad schema, unknown model, no credit) raises ``RuntimeError`` with OpenRouter's message.
    """
    key = api_key or config.OPENROUTER_API_KEY
    if not key:
        raise ValueError("Set OPENROUTER_API_KEY in lmsrag/.env.")
    meter = meter or COST
    opts = dict(options or {})
    payload: dict[str, Any] = {"model": model, "messages": [{"role": "user", "content": prompt}],
                               "usage": {"include": True}}
    for name, field in (("temperature", "temperature"), ("top_p", "top_p"), ("top_k", "top_k"), ("min_p", "min_p"),
                        ("presence_penalty", "presence_penalty"), ("frequency_penalty", "frequency_penalty"),
                        ("repetition_penalty", "repetition_penalty"), ("seed", "seed"),
                        ("num_predict", "max_tokens"), ("max_tokens", "max_tokens")):
        if opts.get(name) is not None:
            payload[field] = opts[name]
    if json_schema is not None:
        payload["response_format"] = (
            {"type": "json_object"} if isinstance(json_schema, str)
            else {"type": "json_schema", "json_schema": {"name": "response", "strict": True, "schema": json_schema}})
    if reasoning is not None:
        payload["reasoning"] = dict(reasoning)
    if provider is not None:
        payload["provider"] = dict(provider)
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    url = f"{config.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions"
    delay, last = 2.0, "no attempt"
    for attempt in range(attempts):
        meter.check()
        started = time.perf_counter()
        try:
            with request.urlopen(request.Request(url, data=body, headers=headers, method="POST"),
                                 timeout=timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            last = f"HTTP {exc.code}: {_http_error_text(exc)}"
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            if (exc.code in _OPENROUTER_RETRY or (exc.code == 402 and retry_after)) and attempt < attempts - 1:
                time.sleep(_retry_after(retry_after, delay))
                delay = min(delay * 2, 60.0)
                continue
            raise RuntimeError(f"OpenRouter refused the request for {model}: {last}") from None
        except (error.URLError, TimeoutError, ConnectionError, OSError, ValueError) as exc:
            last = f"{type(exc).__name__}: {exc}"
            if attempt < attempts - 1:
                time.sleep(delay)
                delay = min(delay * 2, 60.0)
                continue
            raise RuntimeError(f"Could not reach OpenRouter for {model}: {last}") from None
        seconds = time.perf_counter() - started
        usage = result.get("usage") or {}
        cost = float(usage.get("cost") or 0.0)
        meter.add(cost)
        choices = result.get("choices") or []
        choice = choices[0] if choices else {}
        finish = choice.get("finish_reason")
        if result.get("error") or not choices or finish == "error":
            err = result.get("error") or choice.get("error") or {}
            last = f"provider error: {err.get('message', err) if isinstance(err, dict) else err}"
            if attempt < attempts - 1:
                time.sleep(delay)
                delay = min(delay * 2, 60.0)
                continue
            raise RuntimeError(f"OpenRouter returned no answer for {model}: {last}")
        message = choice.get("message") or {}
        details = usage.get("completion_tokens_details") or {}
        return {
            "message": {"role": "assistant", "content": message.get("content") or "",
                        "reasoning": message.get("reasoning")},
            "prompt_eval_count": int(usage.get("prompt_tokens") or 0),
            "eval_count": int(usage.get("completion_tokens") or 0),
            "total_duration": int(seconds * 1e9),
            "done_reason": "length" if finish == "length" else (finish or "stop"),
            "cost": cost,
            "reasoning_tokens": int(details.get("reasoning_tokens") or 0),
            "provider": result.get("provider"),
            "model": result.get("model"),
            "generation_id": result.get("id"),
        }
    raise RuntimeError(f"OpenRouter gave up on {model}: {last}")


def openrouter_key_info(api_key: str | None = None, timeout: float = 30.0) -> dict[str, Any]:
    """Spend and limit of the API key (``usage``, ``limit``, ``limit_remaining`` in USD); never the key itself."""
    key = api_key or config.OPENROUTER_API_KEY
    if not key:
        raise ValueError("Set OPENROUTER_API_KEY in lmsrag/.env.")
    req = request.Request(f"{config.OPENROUTER_BASE_URL.rstrip('/')}/key",
                          headers={"Authorization": f"Bearer {key}"})
    try:
        with request.urlopen(req, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8")).get("data", {})
    except error.HTTPError as exc:
        hint = " (is an older OPENROUTER_API_KEY set outside lmsrag/.env?)" if exc.code == 401 else ""
        raise RuntimeError(f"OpenRouter key check failed: HTTP {exc.code}{hint}") from None
    return {k: data.get(k) for k in ("usage", "usage_daily", "limit", "limit_remaining", "is_free_tier")}


def _service_provider() -> dict[str, Any] | None:
    only = [p.strip() for p in config.OPENROUTER_PROVIDERS.split(",") if p.strip()]
    quant = [q.strip() for q in config.OPENROUTER_QUANTIZATIONS.split(",") if q.strip()]
    provider: dict[str, Any] = {"sort": "price"}
    if only:
        provider["only"] = only
    if quant:
        provider["quantizations"] = quant
    return provider


def _generate_openrouter(prompt: str, model_name: str, json_mode: bool,
                         json_schema: dict[str, Any] | None) -> str:
    result = openrouter_chat(
        prompt, model=model_name,
        options={"temperature": 0, "num_predict": config.OPENROUTER_MAX_NEW_TOKENS},
        json_schema=(json_schema or "json") if json_mode else None,
        reasoning={"enabled": False}, provider=_service_provider(),
    )
    answer = result["message"]["content"].strip()
    if not answer:
        raise ValueError("OpenRouter returned an empty response.")
    return answer


def _transformers_model(model_name: str) -> tuple[Any, Any]:
    if model_name not in _models:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

        if not torch.cuda.is_available():
            raise RuntimeError("Backend transformers requires a CUDA GPU; enable GPU in Colab.")
        quantization = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
        )
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = AutoModelForCausalLM.from_pretrained(
            model_name,
            quantization_config=quantization,
            device_map="auto",
            torch_dtype=torch.float16,
        )
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        _models[model_name] = tokenizer, model
    return _models[model_name]


def _generate_transformers(prompt: str, model_name: str) -> str:
    import torch

    tokenizer, model = _transformers_model(model_name)
    inputs = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt}],
        tokenize=True,
        add_generation_prompt=True,
        return_tensors="pt",
        return_dict=True,
        truncation=True,
        max_length=config.TRANSFORMERS_CONTEXT_LENGTH,
    )
    inputs = {key: value.to(model.device) for key, value in inputs.items()}
    with torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=config.TRANSFORMERS_MAX_NEW_TOKENS,
            do_sample=False,
            pad_token_id=tokenizer.pad_token_id,
        )
    answer = tokenizer.decode(
        output[0, inputs["input_ids"].shape[-1]:], skip_special_tokens=True
    ).strip()
    if not answer:
        raise ValueError("Transformers model returned an empty response.")
    return answer


def _generate_ollama(prompt: str, model_name: str, json_mode: bool,
                     json_schema: dict[str, Any] | None) -> str:
    payload: dict[str, Any] = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"num_ctx": config.OLLAMA_CONTEXT_LENGTH,
                    "num_predict": config.OLLAMA_MAX_NEW_TOKENS, "temperature": 0},
    }
    if json_mode:
        payload["format"] = json_schema or "json"
    if model_name.casefold().startswith("qwen3"):
        payload["think"] = False
    req = request.Request(
        f"{config.OLLAMA_BASE_URL.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=300) as response:
            result = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(f"Could not call Ollama at {config.OLLAMA_BASE_URL}.") from exc
    answer = result.get("message", {}).get("content")
    if not answer:
        raise ValueError("Ollama returned an empty response.")
    return answer.strip()


def ollama_chat(prompt: str, *, model: str, options: dict[str, Any],
                json_schema: dict[str, Any] | str | None = None, think: bool | None = False,
                base_url: str | None = None, timeout: float = 600.0) -> dict[str, Any]:
    """One non-streaming ``/api/chat`` call; returns Ollama's whole response (content, durations, token counts).

    ``options`` goes to Ollama unchanged (``temperature``, ``top_p``, ``num_ctx``, ``num_predict``, ``seed``).
    ``think=False`` turns off the thinking mode of Qwen3 through the API field; ``None`` leaves the field out for
    models without a thinking mode.
    """
    payload: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": dict(options),
    }
    if json_schema is not None:
        payload["format"] = json_schema
    if think is not None:
        payload["think"] = bool(think)
    url = f"{(base_url or config.OLLAMA_BASE_URL).rstrip('/')}/api/chat"
    req = request.Request(url, data=json.dumps(payload).encode("utf-8"),
                          headers={"Content-Type": "application/json"}, method="POST")
    try:
        with request.urlopen(req, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(f"Could not call Ollama at {url}: {exc}") from exc
    if not isinstance(result, dict) or not isinstance(result.get("message"), dict):
        raise ValueError("Ollama returned no message")
    return result


def _generate_groq(prompt: str, model_name: str) -> str:
    global _groq_client, _last_groq_request
    if not config.GROQ_API_KEY:
        raise ValueError("Set GROQ_API_KEY in the environment or .env file.")
    if _groq_client is None:
        from groq import Groq
        _groq_client = Groq(api_key=config.GROQ_API_KEY)
    for attempt in range(config.GROQ_RETRY_ATTEMPTS):
        delay = config.GROQ_RATE_LIMIT - (time.perf_counter() - _last_groq_request)
        if delay > 0:
            time.sleep(delay)
        _last_groq_request = time.perf_counter()
        try:
            response = _groq_client.chat.completions.create(
                model=model_name, messages=[{"role": "user", "content": prompt}]
            )
            answer = response.choices[0].message.content
            if not answer:
                raise ValueError("Groq returned an empty response.")
            return answer.strip()
        except Exception:
            if attempt == config.GROQ_RETRY_ATTEMPTS - 1:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("Groq retry loop ended unexpectedly.")


def generate_answer(prompt: str, model: str | None = None, json_mode: bool = False,
                    json_schema: dict[str, Any] | None = None) -> tuple[str, float]:
    """Generate text with the configured Transformers, Ollama, OpenRouter or Groq backend."""
    started = time.perf_counter()
    model_name = model or config.GENERATION_MODEL
    backend = config.LLM_BACKEND
    if backend == "transformers":
        answer = _generate_transformers(prompt, model_name)
    elif backend == "ollama":
        answer = _generate_ollama(prompt, model_name, json_mode, json_schema)
    elif backend == "openrouter":
        answer = _generate_openrouter(prompt, model_name, json_mode, json_schema)
    elif backend == "groq":
        answer = _generate_groq(prompt, model_name)
    else:
        raise ValueError(f"Unsupported LLM_BACKEND: {backend!r}")
    return answer, time.perf_counter() - started
