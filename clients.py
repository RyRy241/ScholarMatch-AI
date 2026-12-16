"""
ScholarMatch AI - LLM Clients
Team 13 - CSC 659/859

Connects OpenAI GPT and Google Gemini to the
scholarship eligibility evaluation pipeline.
"""

import os
import json
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from google import genai
from google.genai import types

from llm.prompts import build_prompt, DECISIONS


# Load API keys from the project directory
ROOT = Path(__file__).resolve().parent.parent

load_dotenv(ROOT / ".env", override=True)


# Model configuration
GPT_MODEL = "gpt-5.4-mini"
GEMINI_MODEL = "gemini-3.1-flash-lite"

MAX_ATTEMPTS = 3
TEMPERATURE = 0


def call_gpt(prompt_text):
    """
    Send a scholarship evaluation prompt to GPT.
    """

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ValueError("OpenAI API key is missing.")

    client = OpenAI(
        api_key=api_key,
        max_retries=0,
        timeout=60
    )

    response = client.chat.completions.create(
        model=GPT_MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt_text
            }
        ],
        reasoning_effort="none",
        temperature=TEMPERATURE,
        response_format={
            "type": "json_object"
        },
        max_completion_tokens=2000
    )

    raw_response = response.choices[0].message.content

    return {
        "raw_response": raw_response or "",
        "model_version": response.model
    }


def call_gemini(prompt_text):
    """
    Send a scholarship evaluation prompt to Gemini.
    """

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError("Gemini API key is missing.")

    with genai.Client(api_key=api_key) as client:

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt_text,
            config=types.GenerateContentConfig(
                temperature=TEMPERATURE,
                response_mime_type="application/json",
                max_output_tokens=3000
            )
        )

        raw_response = response.text or ""

        return {
            "raw_response": raw_response,
            "model_version": (
                getattr(response, "model_version", None)
                or GEMINI_MODEL
            )
        }


def parse_response(raw_response, prompt_type):
    """
    Convert the AI response into a Python dictionary
    and validate the required output format.
    """

    try:
        result = json.loads(raw_response)

    except json.JSONDecodeError:
        raise ValueError(
            "The model did not return valid JSON."
        )

    if not isinstance(result, dict):
        raise ValueError(
            "The response must be a JSON object."
        )

    required_fields = [
        "decision",
        "requirements",
        "explanation"
    ]

    for field in required_fields:
        if field not in result:
            raise ValueError(
                f"Missing response field: {field}"
            )

    if result["decision"] not in DECISIONS:
        raise ValueError(
            "Invalid eligibility decision."
        )

    if not isinstance(result["requirements"], list):
        raise ValueError(
            "Requirements must be a list."
        )

    if not isinstance(result["explanation"], str):
        raise ValueError(
            "Explanation must be a string."
        )

    if not result["explanation"].strip():
        raise ValueError(
            "The explanation is empty."
        )

    if prompt_type == "basic":
        if result["requirements"]:
            raise ValueError(
                "Basic prompt requires an empty requirements list."
            )

    if prompt_type == "structured":

        if not result["requirements"]:
            raise ValueError(
                "Structured requirements are missing."
            )

        for item in result["requirements"]:

            if not isinstance(item, dict):
                raise ValueError(
                    "Invalid requirement format."
                )

            for field in [
                "requirement",
                "student_value",
                "met"
            ]:
                if field not in item:
                    raise ValueError(
                        f"Missing requirement field: {field}"
                    )

            if item["met"] not in [
                "yes",
                "no",
                "unknown"
            ]:
                raise ValueError(
                    "Invalid requirement status."
                )

    return result


def request_model(system, prompt_text):
    """
    Call the selected AI model.
    Retry temporary API failures.
    """

    if system not in ("gpt", "gemini"):
        raise ValueError(
            "System must be gpt or gemini."
        )

    for attempt in range(MAX_ATTEMPTS):

        try:
            if system == "gpt":
                return call_gpt(prompt_text)

            return call_gemini(prompt_text)

        except Exception as error:

            status = (
                getattr(error, "status_code", None)
                or getattr(error, "code", None)
            )

            error_code = getattr(error, "code", None)

            if error_code in (
                "credit_balance_exhausted",
                "insufficient_quota"
            ):
                raise

            temporary_errors = {
                408, 429, 500, 502, 503, 504
            }

            if (
                status not in temporary_errors
                or attempt == MAX_ATTEMPTS - 1
            ):
                raise

            wait_time = 5 * (2 ** attempt)

            print(
                f"Temporary API error. "
                f"Retrying in {wait_time} seconds..."
            )

            time.sleep(wait_time)


def evaluate_one(system, prompt, scholarship, profile):
    """
    Evaluate one student profile against one scholarship.

    This function is used by both the Streamlit
    application and the batch evaluation pipeline.
    """

    system = system.strip().lower()
    prompt = prompt.strip().lower()

    prompt_text = build_prompt(
        prompt,
        scholarship,
        profile
    )

    response = request_model(
        system,
        prompt_text
    )

    raw_response = response["raw_response"]

    try:
        result = parse_response(
            raw_response,
            prompt
        )

        result["parse_ok"] = True

    except ValueError as error:

        result = {
            "decision": None,
            "requirements": [],
            "explanation": "",
            "parse_ok": False,
            "parse_error": str(error)
        }

    result["system"] = system
    result["prompt"] = prompt
    result["model_version"] = response["model_version"]
    result["raw_response"] = raw_response

    return result