"""Optional bridge to the team's LLM client, without hard-coding an SDK."""

from __future__ import annotations

from importlib import import_module
from typing import Any


class ModelIntegrationUnavailable(RuntimeError):
    pass


def evaluate_with_model(
    system: str,
    prompt: str,
    scholarship: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    """Call llm.clients.evaluate_one (Atiksha) and check the answer has a valid decision."""
    try:
        clients = import_module("llm.clients")
    except ImportError as exc:
        raise ModelIntegrationUnavailable(
            f"GPT/Gemini are not available ({exc}). Run `pip install -r requirements.txt` "
            "and add your API keys to .env. You can still use the Baseline screen."
        ) from exc

    evaluator = getattr(clients, "evaluate_one", None)
    if not callable(evaluator):
        raise ModelIntegrationUnavailable(
            "Add evaluate_one(system, prompt, scholarship, profile) to llm/clients.py, "
            "or update app/model_adapter.py to match the team's client interface."
        )

    result = evaluator(
        system=system,
        prompt=prompt,
        scholarship=scholarship,
        profile=profile,
    )
    if not isinstance(result, dict):
        raise ValueError("The LLM client must return a parsed JSON object.")
    if result.get("decision") not in ("Eligible", "Not Eligible", "Needs More Information"):
        raise ValueError("The LLM response has an invalid or missing decision.")
    result.setdefault("requirements", [])
    result.setdefault("explanation", "No explanation was returned.")
    return result
