
from google.genai import errors as genai_errors
from openai import APITimeoutError

from skilltest.adapters.gemini import classify_gemini_error
from skilltest.adapters.groq import classify_groq_error


def test_gemini_classifies_timeout():
    assert classify_gemini_error(TimeoutError("timed out")) == "timeout"


def test_gemini_classifies_provider_error():
    error = genai_errors.APIError(500, "Server error")
    assert classify_gemini_error(error) == "provider_api_error"


def test_gemini_classifies_invalid_tool():
    error = Exception("Attempted to call tool not in request.tools")
    assert classify_gemini_error(error) == "invalid_tool_name"


def test_gemini_classifies_unknown_error():
    assert classify_gemini_error(Exception("Unexpected failure")) == "agent_error"


def test_groq_classifies_timeout():
    assert classify_groq_error(TimeoutError("timed out")) == "timeout"


def test_groq_classifies_api_timeout():
    error = APITimeoutError(request=None)
    assert classify_groq_error(error) == "timeout"


def test_groq_classifies_invalid_tool():
    error = Exception("Attempted to call tool not in request.tools")
    assert classify_groq_error(error) == "invalid_tool_name"


def test_groq_classifies_malformed_tool_call():
    error = Exception("tool_use_failed")
    assert classify_groq_error(error) == "malformed_tool_call"


def test_groq_classifies_unknown_error():
    assert classify_groq_error(Exception("Unexpected failure")) == "agent_error"
