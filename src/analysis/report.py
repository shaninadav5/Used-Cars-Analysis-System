"""Assemble the five original analyses into one Markdown report plus charts."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import duckdb

from src.analysis.dealer_owner import (
    ANALYSIS_TITLE as DEALER_OWNER_TITLE,
    CHART_FILENAME as DEALER_OWNER_CHART,
    SQL_INTRO as DEALER_OWNER_SQL_INTRO,
    compute_dealer_owner,
    write_dealer_owner_chart,
)
from src.analysis.price_per_mile import (
    ANALYSIS_TITLE as PRICE_PER_MILE_TITLE,
    CHART_FILENAME as PRICE_PER_MILE_CHART,
    SQL_INTRO as PRICE_PER_MILE_SQL_INTRO,
    compute_price_per_mile,
    write_price_per_mile_chart,
)
from src.analysis.state_premium import (
    ANALYSIS_TITLE as STATE_PREMIUM_TITLE,
    CHART_FILENAME as STATE_PREMIUM_CHART,
    SQL_INTRO as STATE_PREMIUM_SQL_INTRO,
    compute_state_premium,
    write_state_premium_chart,
)
from src.analysis.tipping_age import (
    ANALYSIS_TITLE as TIPPING_AGE_TITLE,
    CHART_FILENAME as TIPPING_AGE_CHART,
    SQL_INTRO as TIPPING_SQL_INTRO,
    compute_tipping_points,
    write_tipping_chart,
)
from src.analysis.title_mismatch import (
    ANALYSIS_TITLE as TITLE_MISMATCH_TITLE,
    CHART_FILENAME as TITLE_MISMATCH_CHART,
    SQL_INTRO as TITLE_MISMATCH_SQL_INTRO,
    compute_title_mismatch,
    write_title_mismatch_chart,
)
from src.common.paths import (
    LISTINGS_TABLE,
    analysis_report_path,
    charts_dir,
    ensure_dirs,
)

SECTION_TITLES = (
    TIPPING_AGE_TITLE,
    PRICE_PER_MILE_TITLE,
    STATE_PREMIUM_TITLE,
    DEALER_OWNER_TITLE,
    TITLE_MISMATCH_TITLE,
)

TOKEN_RE = re.compile(
    r"```sql\s*\n(.*?)```|!\[([^\]]*)\]\(([^)]+)\)",
    re.DOTALL,
)
DETAILS_RE = re.compile(r"</?details>|<summary>.*?</summary>", re.DOTALL)


@dataclass(frozen=True)
class ReportSection:
    title: str
    sql: str
    kpi_label: str
    kpi_value: str
    chart_relpath: str
    explanation: str
    sql_intro: str = ""


@dataclass(frozen=True)
class MarkdownBlock:
    text: str


@dataclass(frozen=True)
class SqlBlock:
    sql: str


@dataclass(frozen=True)
class ImageBlock:
    path: Path
    alt: str


def numbered_heading(number: int, title: str) -> str:
    return f"{number}. {title}"


def _numeric_block(section: ReportSection) -> str:
    value = section.kpi_value.strip()
    if "\n" in value:
        return f"**{section.kpi_label}:**\n\n{value}"
    return f"**{section.kpi_label}:** {value}"


def render_section(section: ReportSection, number: int) -> str:
    """One analysis: numbered heading, SQL, KPI, chart, explanation."""
    heading = numbered_heading(number, section.title)
    sql_block = [
        "### SQL",
        "",
    ]
    if section.sql_intro.strip():
        sql_block.extend([section.sql_intro.strip(), ""])
    sql_block.extend(
        [
            "<details>",
            "<summary>Show SQL query</summary>",
            "",
            "```sql",
            section.sql.strip(),
            "```",
            "",
            "</details>",
            "",
        ]
    )
    return "\n".join(
        [
            f"## {heading}",
            "",
            *sql_block,
            "### Numeric result",
            "",
            _numeric_block(section),
            "",
            "### Chart",
            "",
            f"![{heading}]({section.chart_relpath})",
            "",
            "### Explanation",
            "",
            section.explanation.strip(),
            "",
        ]
    )


def render_report(sections: list[ReportSection]) -> str:
    """Full Markdown report. Headings are numbered 1–5 plus the frozen titles."""
    parts = [
        "# Original Analysis Report",
        "",
        "Five original questions on the Craigslist used-car listings warehouse. "
        "Each section is a SQL query, a numeric KPI, a chart, and a short explanation.",
        "",
    ]
    parts.extend(
        render_section(section, number)
        for number, section in enumerate(sections, start=1)
    )
    return "\n".join(parts).rstrip() + "\n"


def write_report(text: str, path: Path | None = None) -> Path:
    """Write the report, creating the reports directory if needed."""
    target = Path(path) if path is not None else analysis_report_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


def _chart_relpath(chart_path: Path, report_path: Path) -> str:
    try:
        return chart_path.resolve().relative_to(report_path.resolve().parent).as_posix()
    except ValueError:
        return f"charts/{chart_path.name}"


def generate_report(
    connection: duckdb.DuckDBPyConnection,
    *,
    table: str = LISTINGS_TABLE,
    report_path: Path | None = None,
    chart_directory: Path | None = None,
) -> Path:
    """Run all five analyses, write charts, and write `original_analysis.md`."""
    ensure_dirs()
    target = Path(report_path) if report_path is not None else analysis_report_path()
    charts = Path(chart_directory) if chart_directory is not None else charts_dir()
    charts.mkdir(parents=True, exist_ok=True)

    tipping = compute_tipping_points(connection, table=table)
    tipping_chart = write_tipping_chart(tipping, charts / TIPPING_AGE_CHART)

    dpm = compute_price_per_mile(connection, table=table)
    dpm_chart = write_price_per_mile_chart(dpm, charts / PRICE_PER_MILE_CHART)

    premium = compute_state_premium(connection, table=table)
    premium_chart = write_state_premium_chart(premium, charts / STATE_PREMIUM_CHART)

    dealer = compute_dealer_owner(connection, table=table)
    dealer_chart = write_dealer_owner_chart(dealer, charts / DEALER_OWNER_CHART)

    mismatch = compute_title_mismatch(connection, table=table)
    mismatch_chart = write_title_mismatch_chart(mismatch, charts / TITLE_MISMATCH_CHART)

    results = (
        (TIPPING_AGE_TITLE, tipping, tipping_chart),
        (PRICE_PER_MILE_TITLE, dpm, dpm_chart),
        (STATE_PREMIUM_TITLE, premium, premium_chart),
        (DEALER_OWNER_TITLE, dealer, dealer_chart),
        (TITLE_MISMATCH_TITLE, mismatch, mismatch_chart),
    )
    sql_intros = {
        TIPPING_AGE_TITLE: TIPPING_SQL_INTRO,
        PRICE_PER_MILE_TITLE: PRICE_PER_MILE_SQL_INTRO,
        STATE_PREMIUM_TITLE: STATE_PREMIUM_SQL_INTRO,
        DEALER_OWNER_TITLE: DEALER_OWNER_SQL_INTRO,
        TITLE_MISMATCH_TITLE: TITLE_MISMATCH_SQL_INTRO,
    }
    sections = [
        ReportSection(
            title=title,
            sql=result.sql,
            kpi_label=result.kpi_label,
            kpi_value=result.kpi_value,
            chart_relpath=_chart_relpath(chart, target),
            explanation=result.explanation,
            sql_intro=sql_intros.get(title, ""),
        )
        for title, result, chart in results
    ]
    return write_report(render_report(sections), target)


def _plain_markdown(text: str) -> str:
    return DETAILS_RE.sub("", text)


def iter_report_blocks(
    markdown: str, base_dir: Path
) -> list[MarkdownBlock | SqlBlock | ImageBlock]:
    """Split a report so Streamlit can collapse SQL and render local charts."""
    blocks: list[MarkdownBlock | SqlBlock | ImageBlock] = []
    pos = 0
    for match in TOKEN_RE.finditer(markdown):
        if match.start() > pos:
            text = _plain_markdown(markdown[pos : match.start()])
            if text.strip():
                blocks.append(MarkdownBlock(text))
        if match.group(1) is not None:
            blocks.append(SqlBlock(match.group(1).strip()))
        else:
            rel = match.group(3).replace("\\", "/")
            blocks.append(ImageBlock(path=base_dir / rel, alt=match.group(2)))
        pos = match.end()
    if pos < len(markdown):
        text = _plain_markdown(markdown[pos:])
        if text.strip():
            blocks.append(MarkdownBlock(text))
    elif not blocks:
        blocks.append(MarkdownBlock(markdown))
    return blocks
