import time
from dataclasses import dataclass
from functools import cache

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from lynx.config import MAXIMUM_RETRIES, RETRY_WAIT_SECONDS, TEMPERATURE
from lynx.schemas import CaseAssessment

RETRYABLE_STATUS_CODES = {429, 500, 503}


@dataclass(frozen=True)
class AssessmentResult:
    model_name: str
    assessment: CaseAssessment | None
    input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    latency_seconds: float = 0.0
    error: str | None = None


@cache
def get_client():
    load_dotenv()
    return genai.Client()


def call_model(prompt, model_name, system_instruction):
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_schema=CaseAssessment,
        temperature=TEMPERATURE,
    )
    started = time.perf_counter()
    response = get_client().models.generate_content(model=model_name, contents=prompt, config=config)
    latency_seconds = time.perf_counter() - started

    usage = response.usage_metadata
    return AssessmentResult(
        model_name=model_name,
        assessment=CaseAssessment.model_validate_json(response.text),
        input_tokens=usage.prompt_token_count or 0,
        output_tokens=usage.candidates_token_count or 0,
        thinking_tokens=usage.thoughts_token_count or 0,
        latency_seconds=latency_seconds,
    )


def request_assessment(prompt, model_name, system_instruction):
    for attempt in range(MAXIMUM_RETRIES + 1):
        try:
            return call_model(prompt, model_name, system_instruction)
        except errors.APIError as error:
            if error.code not in RETRYABLE_STATUS_CODES or attempt == MAXIMUM_RETRIES:
                return AssessmentResult(model_name=model_name, assessment=None, error=str(error))
            time.sleep(RETRY_WAIT_SECONDS * 2**attempt)
        except ValidationError as error:
            return AssessmentResult(model_name=model_name, assessment=None, error=str(error))
