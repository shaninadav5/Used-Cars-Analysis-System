from src.common.messages import (
    ANALYSIS_NOT_RUN,
    ANALYSIS_STUB,
    INSIGHTS_STUB,
    INVALID_RESPONSE,
    API_ERROR,
    INVALID_ARGUMENT,
    MISSING_API_KEY,
    MODEL_NOT_FOUND,
    NETWORK_ERROR,
    PERMISSION_DENIED,
    PIPELINE_STUB,
    QUOTA_EXCEEDED,
    VALIDATION_NOT_RUN,
    VALIDATION_PASSED_STAMP,
)


def test_user_messages_are_non_empty():
    for text in (
        PIPELINE_STUB,
        ANALYSIS_STUB,
        ANALYSIS_NOT_RUN,
        VALIDATION_NOT_RUN,
        INSIGHTS_STUB,
        MISSING_API_KEY,
        NETWORK_ERROR,
        INVALID_RESPONSE,
        QUOTA_EXCEEDED,
        API_ERROR,
        INVALID_ARGUMENT,
        PERMISSION_DENIED,
        MODEL_NOT_FOUND,
        VALIDATION_PASSED_STAMP,
    ):
        assert isinstance(text, str) and text.strip()


def test_validation_not_run_message_is_actionable():
    assert "docker compose run --rm pipeline" in VALIDATION_NOT_RUN
