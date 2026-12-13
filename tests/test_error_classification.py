
from google.genai import errors as genai_errors
import httpx
from openai import RateLimitError, APIConnectionError, APITimeoutError
from skilltest.adapters.gemini import classify_gemini_error
from skilltest.adapters.groq import classify_groq_error
from skilltest.adapters.openai import classify_openai_error
from skilltest.adapters.mistral import classify_mistral_error
from openai import RateLimitError, APIStatusError
from mistralai.client.errors import SDKError


def test_gemini_classifies_timeout():
    assert classify_gemini_error(TimeoutError("timed out")) == "timeout"


def test_gemini_classifies_server_error():
    error = genai_errors.APIError(500, "Server error")
    assert classify_gemini_error(error) == "server_error"


def test_gemini_classifies_invalid_tool():
    error = Exception("Attempted to call tool not in request.tools")
    assert classify_gemini_error(error) == "invalid_tool_name"


def test_gemini_classifies_unknown_error():
    assert classify_gemini_error(Exception("Unexpected failure")) == "agent_error"


def test_groq_classifies_timeout():
    assert classify_groq_error(TimeoutError("timed out")) == "timeout"


def test_groq_classifies_api_timeout():
    error = APITimeoutError(
        request=httpx.Request("POST", "https://api.groq.com")
    )   
    assert classify_groq_error(error) == "timeout"


def test_groq_classifies_invalid_tool():
    error = Exception("Attempted to call tool not in request.tools")
    assert classify_groq_error(error) == "invalid_tool_name"


def test_groq_classifies_malformed_tool_call():
    error = Exception("tool_use_failed")
    assert classify_groq_error(error) == "malformed_tool_call"


def test_groq_classifies_unknown_error():
    assert classify_groq_error(Exception("Unexpected failure")) == "agent_error"


def make_rate_limit_error():
    request = httpx.Request("POST", "https://api.example.com")
    response = httpx.Response(
        429,
        request=request,
        headers={"retry-after": "1"},
    )
    return RateLimitError(
        "Rate limit exceeded",
        response=response,
        body=None,
    )


def test_groq_classifies_rate_limit():
    assert classify_groq_error(make_rate_limit_error()) == "rate_limit"


def test_openai_classifies_rate_limit():
    assert classify_openai_error(make_rate_limit_error()) == "rate_limit"


def test_groq_classifies_connection_error():
    error = APIConnectionError(request=httpx.Request(
        "POST", "https://api.example.com"
    ))
    assert classify_groq_error(error) == "connection_error"


def test_openai_classifies_connection_error():
    error = APIConnectionError(request=httpx.Request(
        "POST", "https://api.example.com"
    ))
    assert classify_openai_error(error) == "connection_error"

def make_mistral_error(status_code):
    request = httpx.Request(
        "POST",
        "https://api.example.com",
    )
    response = httpx.Response(
        status_code,
        request=request,
    )
    return SDKError(
        "Mistral API error",
        raw_response=response,
    )


def test_mistral_classifies_rate_limit():
    assert classify_mistral_error(make_mistral_error(429)) == "rate_limit"


def test_mistral_classifies_server_error():
    assert classify_mistral_error(make_mistral_error(500)) == "server_error"


def test_mistral_classifies_provider_error():
    assert classify_mistral_error(make_mistral_error(400)) == "provider_api_error"