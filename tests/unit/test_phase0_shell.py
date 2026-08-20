from src.analysis import run as run_analysis
from src.common.messages import (
    ANALYSIS_STUB,
    INSIGHTS_STUB,
    INVALID_RESPONSE,
    MISSING_API_KEY,
    NETWORK_ERROR,
    PIPELINE_STUB,
)
from src.pipeline import run as run_pipeline


def test_pipeline_stub_prints_and_succeeds(capsys):
    assert run_pipeline() == 0
    assert PIPELINE_STUB in capsys.readouterr().out


def test_analysis_stub_prints_and_succeeds(capsys):
    assert run_analysis() == 0
    assert ANALYSIS_STUB in capsys.readouterr().out


def test_user_messages_are_non_empty():
    for text in (
        PIPELINE_STUB,
        ANALYSIS_STUB,
        INSIGHTS_STUB,
        MISSING_API_KEY,
        NETWORK_ERROR,
        INVALID_RESPONSE,
    ):
        assert isinstance(text, str) and text.strip()
