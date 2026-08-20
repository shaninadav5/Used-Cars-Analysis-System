"""Dataset acquisition: reuse a local file, else download from Kaggle.

The resolution order is a spec decision (spec.md clarifications, research.md
R3): an existing raw file wins over the API so a repeat run never re-downloads
roughly 1.5 GB. Every outcome is reported, so a stale local file is never
mistaken for a fresh download.

The decision itself is a pure function over two booleans, which keeps all four
branches unit-testable without touching the network.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Mapping

from src.common import messages
from src.common.paths import find_raw_files, raw_dir

# The API slug differs from the browser URL: the page at
# /datasets/austinreese/craigslist-vehicles resolves to this identifier, and
# asking the API for the URL slug returns 403, not 404.
KAGGLE_DATASET = "austinreese/craigslist-carstrucks-data"
KAGGLE_TOKEN_ENV = "KAGGLE_API_TOKEN"
KAGGLE_USERNAME_ENV = "KAGGLE_USERNAME"
KAGGLE_KEY_ENV = "KAGGLE_KEY"


class Source(str, Enum):
    """Where the dataset came from."""

    LOCAL_FILE = "local_file"
    KAGGLE_API = "kaggle_api"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class SourceDecision:
    source: Source
    reason: str


@dataclass(frozen=True)
class Acquisition:
    """The resolved dataset file plus the log lines explaining how it got here."""

    path: Path
    source: Source
    log: tuple[str, ...]


class DatasetUnavailableError(RuntimeError):
    """Neither a local file nor a working Kaggle download was available."""


def has_kaggle_credentials(environment: Mapping[str, str] | None = None) -> bool:
    """True when Kaggle can authenticate from the environment.

    Kaggle's settings page now issues a single ``KAGGLE_API_TOKEN``. The
    username and key pair still works and is what the settings page calls
    "Legacy API Credentials", so both forms are accepted; the client tries the
    token first and falls back to the pair.
    """
    env = os.environ if environment is None else environment

    if env.get(KAGGLE_TOKEN_ENV, "").strip():
        return True

    return all(env.get(name, "").strip() for name in (KAGGLE_USERNAME_ENV, KAGGLE_KEY_ENV))


def resolve_source(*, has_local_file: bool, has_credentials: bool) -> SourceDecision:
    """Choose an acquisition source without performing any I/O."""
    if has_local_file:
        return SourceDecision(
            Source.LOCAL_FILE,
            "A dataset file is already present, so the download was skipped.",
        )

    if has_credentials:
        return SourceDecision(
            Source.KAGGLE_API,
            "No local dataset file; Kaggle credentials are set.",
        )

    return SourceDecision(Source.UNAVAILABLE, messages.KAGGLE_CREDENTIALS_MISSING)


def download_from_kaggle(destination: Path) -> None:
    """Download the dataset archive into ``destination``.

    The import is deliberately local: importing ``kaggle`` authenticates as a
    side effect and raises when no credentials exist, which would break the
    manual-file path for anyone without a Kaggle account.
    """
    destination.mkdir(parents=True, exist_ok=True)

    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    api.dataset_download_files(KAGGLE_DATASET, path=str(destination), unzip=False)


def acquire_dataset(
    downloader: Callable[[Path], None] = download_from_kaggle,
    environment: Mapping[str, str] | None = None,
) -> Acquisition:
    """Resolve a usable dataset file, following the documented fallback chain.

    Raises:
        DatasetUnavailableError: no local file and no successful download.
    """
    log: list[str] = []

    local = find_raw_files()
    decision = resolve_source(
        has_local_file=bool(local),
        has_credentials=has_kaggle_credentials(environment),
    )
    log.append(decision.reason)

    if decision.source is Source.LOCAL_FILE:
        chosen = local[0]
        log.append(messages.USING_LOCAL_FILE.format(path=chosen))
        return Acquisition(chosen, Source.LOCAL_FILE, tuple(log))

    if decision.source is Source.KAGGLE_API:
        try:
            downloader(raw_dir())
        except Exception as error:  # noqa: BLE001 - reported, never re-raised as-is
            log.append(messages.KAGGLE_DOWNLOAD_FAILED.format(reason=error))
        else:
            downloaded = find_raw_files()
            if downloaded:
                chosen = downloaded[0]
                log.append(messages.USING_KAGGLE_DOWNLOAD.format(path=chosen))
                return Acquisition(chosen, Source.KAGGLE_API, tuple(log))
            log.append(
                messages.KAGGLE_DOWNLOAD_FAILED.format(
                    reason="the download left no usable file in data/raw/"
                )
            )

        # A failed or empty download may still have left an earlier file behind.
        salvaged = find_raw_files()
        if salvaged:
            chosen = salvaged[0]
            log.append(messages.USING_LOCAL_FILE.format(path=chosen))
            return Acquisition(chosen, Source.LOCAL_FILE, tuple(log))

    log.append(messages.DATASET_NOT_FOUND)
    raise DatasetUnavailableError("\n".join(log))
