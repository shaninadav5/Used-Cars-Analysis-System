"""Acquisition tests. No network: the downloader is always a local fake."""

import pytest

from src.common import messages, paths
from src.pipeline.acquire import (
    KAGGLE_KEY_ENV,
    KAGGLE_TOKEN_ENV,
    KAGGLE_USERNAME_ENV,
    Acquisition,
    DatasetUnavailableError,
    Source,
    acquire_dataset,
    has_kaggle_credentials,
    resolve_source,
)


@pytest.fixture
def raw(tmp_path, monkeypatch):
    """Point data/ at a temp directory and clear Kaggle credentials."""
    monkeypatch.setenv(paths.DATA_DIR_ENV, str(tmp_path / "data"))
    monkeypatch.delenv(KAGGLE_TOKEN_ENV, raising=False)
    monkeypatch.delenv(KAGGLE_USERNAME_ENV, raising=False)
    monkeypatch.delenv(KAGGLE_KEY_ENV, raising=False)
    paths.ensure_dirs()
    return paths.raw_dir()


def write_dataset(directory, name="vehicles.csv"):
    path = directory / name
    path.write_text("id,price,year,manufacturer\n1,10000,2014,ford\n")
    return path


def never_called(destination):
    raise AssertionError("the downloader must not run when a local file exists")


def test_local_file_wins_even_when_credentials_are_present():
    decision = resolve_source(has_local_file=True, has_credentials=True)

    assert decision.source is Source.LOCAL_FILE


def test_kaggle_is_used_when_there_is_no_local_file():
    decision = resolve_source(has_local_file=False, has_credentials=True)

    assert decision.source is Source.KAGGLE_API


def test_no_file_and_no_credentials_is_unavailable():
    decision = resolve_source(has_local_file=False, has_credentials=False)

    assert decision.source is Source.UNAVAILABLE
    assert decision.reason == messages.KAGGLE_CREDENTIALS_MISSING


def test_every_decision_explains_itself():
    for has_local_file in (True, False):
        for has_credentials in (True, False):
            decision = resolve_source(
                has_local_file=has_local_file, has_credentials=has_credentials
            )
            assert decision.reason.strip()


@pytest.mark.parametrize(
    "environment",
    [
        {},
        {KAGGLE_TOKEN_ENV: ""},
        {KAGGLE_TOKEN_ENV: "   "},
        {KAGGLE_USERNAME_ENV: "someone"},
        {KAGGLE_KEY_ENV: "abc123"},
        {KAGGLE_USERNAME_ENV: "someone", KAGGLE_KEY_ENV: "   "},
        {KAGGLE_USERNAME_ENV: "", KAGGLE_KEY_ENV: "abc123"},
    ],
)
def test_incomplete_credentials_are_not_credentials(environment):
    assert has_kaggle_credentials(environment) is False


def test_the_single_api_token_is_enough_on_its_own():
    assert has_kaggle_credentials({KAGGLE_TOKEN_ENV: "abc123"})


def test_the_legacy_username_and_key_pair_still_counts():
    assert has_kaggle_credentials(
        {KAGGLE_USERNAME_ENV: "someone", KAGGLE_KEY_ENV: "abc123"}
    )


def test_a_token_alone_reaches_the_kaggle_branch(raw, monkeypatch):
    """A user with only the new token must not be told to fill data/raw/."""
    monkeypatch.setenv(KAGGLE_TOKEN_ENV, "abc123")
    calls = []

    def downloader(destination):
        calls.append(destination)
        write_dataset(destination)

    result = acquire_dataset(downloader=downloader)

    assert calls == [raw]
    assert result.source is Source.KAGGLE_API


def test_existing_file_is_reused_without_downloading(raw):
    expected = write_dataset(raw)

    result = acquire_dataset(downloader=never_called)

    assert result == Acquisition(expected, Source.LOCAL_FILE, result.log)
    assert any("already present" in line for line in result.log)


def test_download_runs_when_no_local_file_exists(raw, monkeypatch):
    monkeypatch.setenv(KAGGLE_USERNAME_ENV, "someone")
    monkeypatch.setenv(KAGGLE_KEY_ENV, "abc123")
    calls = []

    def fake_download(destination):
        calls.append(destination)
        write_dataset(destination, "vehicles.zip")

    result = acquire_dataset(downloader=fake_download)

    assert calls == [raw]
    assert result.source is Source.KAGGLE_API
    assert result.path.name == "vehicles.zip"


def test_download_failure_falls_back_to_an_existing_partial_file(raw, monkeypatch):
    """A download can fail after writing something usable from an earlier run."""
    monkeypatch.setenv(KAGGLE_USERNAME_ENV, "someone")
    monkeypatch.setenv(KAGGLE_KEY_ENV, "abc123")

    def failing_download(destination):
        write_dataset(destination)
        raise RuntimeError("403 Forbidden: accept the dataset terms first")

    result = acquire_dataset(downloader=failing_download)

    assert result.source is Source.LOCAL_FILE
    assert any("403 Forbidden" in line for line in result.log)


def test_download_failure_with_no_file_raises_with_instructions(raw, monkeypatch):
    monkeypatch.setenv(KAGGLE_USERNAME_ENV, "someone")
    monkeypatch.setenv(KAGGLE_KEY_ENV, "abc123")

    def failing_download(destination):
        raise TimeoutError("connection timed out")

    with pytest.raises(DatasetUnavailableError) as raised:
        acquire_dataset(downloader=failing_download)

    reported = str(raised.value)
    assert "connection timed out" in reported
    assert messages.DATASET_NOT_FOUND in reported


def test_silent_download_that_writes_nothing_is_treated_as_failure(raw, monkeypatch):
    monkeypatch.setenv(KAGGLE_USERNAME_ENV, "someone")
    monkeypatch.setenv(KAGGLE_KEY_ENV, "abc123")

    def download_nothing(destination):
        return None

    with pytest.raises(DatasetUnavailableError) as raised:
        acquire_dataset(downloader=download_nothing)

    assert "no usable file" in str(raised.value)


def test_no_file_and_no_credentials_raises_with_instructions(raw):
    with pytest.raises(DatasetUnavailableError) as raised:
        acquire_dataset(downloader=never_called)

    reported = str(raised.value)
    assert messages.DATASET_NOT_FOUND in reported
    assert messages.KAGGLE_CREDENTIALS_MISSING in reported


def test_an_empty_raw_file_does_not_count_as_a_dataset(raw):
    (raw / "vehicles.zip").write_bytes(b"")

    with pytest.raises(DatasetUnavailableError):
        acquire_dataset(downloader=never_called)


def test_credentials_can_be_supplied_without_touching_the_process_env(raw):
    def fake_download(destination):
        write_dataset(destination, "vehicles.zip")

    result = acquire_dataset(
        downloader=fake_download,
        environment={KAGGLE_USERNAME_ENV: "someone", KAGGLE_KEY_ENV: "abc123"},
    )

    assert result.source is Source.KAGGLE_API
