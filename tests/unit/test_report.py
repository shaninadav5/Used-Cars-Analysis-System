"""T024: the Markdown report has five required headings plus SQL/KPI/chart/explanation."""

import duckdb

from src.analysis.dealer_owner import (
    ANALYSIS_TITLE as DEALER_OWNER_TITLE,
    SQL_INTRO as DEALER_OWNER_SQL_INTRO,
)
from src.analysis.price_per_mile import (
    ANALYSIS_TITLE as PRICE_PER_MILE_TITLE,
    SQL_INTRO as PRICE_PER_MILE_SQL_INTRO,
)
from src.analysis.report import (
    SECTION_TITLES,
    ImageBlock,
    MarkdownBlock,
    ReportSection,
    SqlBlock,
    generate_report,
    iter_report_blocks,
    numbered_heading,
    render_report,
    render_section,
    write_report,
)
from src.analysis.runner import EXIT_NO_WAREHOUSE, EXIT_OK, run_analysis
from src.analysis.state_premium import (
    ANALYSIS_TITLE as STATE_PREMIUM_TITLE,
    SQL_INTRO as STATE_PREMIUM_SQL_INTRO,
)
from src.analysis.tipping_age import (
    ANALYSIS_TITLE as TIPPING_AGE_TITLE,
    SQL_INTRO as TIPPING_SQL_INTRO,
)
from src.analysis.title_mismatch import (
    ANALYSIS_TITLE as TITLE_MISMATCH_TITLE,
    SQL_INTRO as TITLE_MISMATCH_SQL_INTRO,
)
from src.common.messages import ANALYSIS_NOT_RUN, PIPELINE_NOT_RUN
from src.common.paths import (
    DUCKDB_PATH_ENV,
    REPORTS_DIR_ENV,
    analysis_report_path,
    charts_dir,
)


REQUIRED_SUBHEADINGS = ("### SQL", "### Numeric result", "### Chart", "### Explanation")


def fake_sections() -> list[ReportSection]:
    return [
        ReportSection(
            title=title,
            sql=f"SELECT '{title}' AS analysis",
            kpi_label="KPI",
            kpi_value="1",
            chart_relpath=f"charts/chart_{index}.png",
            explanation=f"Explanation for {title}.",
        )
        for index, title in enumerate(SECTION_TITLES, start=1)
    ]


def test_section_titles_are_the_five_frozen_analyses():
    assert SECTION_TITLES == (
        TIPPING_AGE_TITLE,
        PRICE_PER_MILE_TITLE,
        STATE_PREMIUM_TITLE,
        DEALER_OWNER_TITLE,
        TITLE_MISMATCH_TITLE,
    )


def test_report_renderer_includes_five_required_headings():
    text = render_report(fake_sections())

    for number, title in enumerate(SECTION_TITLES, start=1):
        assert f"## {numbered_heading(number, title)}" in text


def test_each_section_has_sql_kpi_chart_and_explanation():
    text = render_report(fake_sections())

    for number, title in enumerate(SECTION_TITLES, start=1):
        heading = numbered_heading(number, title)
        start = text.index(f"## {heading}")
        rest = text[start + 3 :]
        nxt = rest.find("\n## ")
        body = rest if nxt < 0 else rest[:nxt]
        for heading_name in REQUIRED_SUBHEADINGS:
            assert heading_name in body, f"{title} is missing {heading_name}"
        assert "```sql" in body
        assert "<details>" in body
        assert "<summary>Show SQL query</summary>" in body
        assert "**KPI:** 1" in body
        assert f"![{heading}]" in body
        assert f"Explanation for {title}." in body


def test_analysis_1_puts_the_sql_intro_under_the_sql_heading():
    section = fake_sections()[0]
    section = ReportSection(
        title=section.title,
        sql=section.sql,
        kpi_label=section.kpi_label,
        kpi_value=section.kpi_value,
        chart_relpath=section.chart_relpath,
        explanation=section.explanation,
        sql_intro=TIPPING_SQL_INTRO,
    )
    text = render_section(section, 1)
    sql_at = text.index("### SQL")
    details_at = text.index("<details>")
    assert TIPPING_SQL_INTRO in text[sql_at:details_at]


def test_write_report_creates_the_reports_directory(tmp_path, monkeypatch):
    monkeypatch.setenv(REPORTS_DIR_ENV, str(tmp_path / "reports"))
    written = write_report("# Original Analysis Report\n")
    assert written == analysis_report_path()
    assert written.is_file()


def test_iter_report_blocks_extracts_collapsed_sql_and_chart_paths(tmp_path):
    markdown = (
        "# Title\n\nintro\n\n"
        "### SQL\n\n"
        "<details>\n<summary>Show SQL query</summary>\n\n"
        "```sql\nSELECT 1\n```\n\n"
        "</details>\n\n"
        "![chart a](charts/a.png)\n\n"
        "between\n\n"
        "![chart b](charts/b.png)\n"
    )
    blocks = iter_report_blocks(markdown, tmp_path)

    assert isinstance(blocks[0], MarkdownBlock)
    assert "intro" in blocks[0].text
    assert "<details>" not in blocks[0].text
    assert blocks[1] == SqlBlock(sql="SELECT 1")
    assert blocks[2] == ImageBlock(path=tmp_path / "charts" / "a.png", alt="chart a")
    assert isinstance(blocks[3], MarkdownBlock)
    assert "between" in blocks[3].text
    assert blocks[4] == ImageBlock(path=tmp_path / "charts" / "b.png", alt="chart b")


def _empty_listings(connection) -> None:
    connection.execute(
        """
        CREATE TABLE listings (
            manufacturer VARCHAR,
            year INTEGER,
            price DOUBLE,
            posting_date VARCHAR,
            odometer DOUBLE,
            drive VARCHAR,
            model VARCHAR,
            state VARCHAR,
            url VARCHAR,
            condition VARCHAR,
            title_status VARCHAR
        )
        """
    )


def test_generate_report_writes_markdown_and_five_charts(tmp_path, monkeypatch):
    monkeypatch.setenv(REPORTS_DIR_ENV, str(tmp_path / "reports"))
    with duckdb.connect(":memory:") as connection:
        _empty_listings(connection)
        written = generate_report(connection)

    text = written.read_text(encoding="utf-8")
    for number, title in enumerate(SECTION_TITLES, start=1):
        assert f"## {numbered_heading(number, title)}" in text
        for heading in REQUIRED_SUBHEADINGS:
            assert heading in text
    assert TIPPING_SQL_INTRO in text
    assert PRICE_PER_MILE_SQL_INTRO in text
    assert STATE_PREMIUM_SQL_INTRO in text
    assert DEALER_OWNER_SQL_INTRO in text
    assert TITLE_MISMATCH_SQL_INTRO in text

    pngs = sorted(path.name for path in charts_dir().glob("*.png"))
    assert pngs == [
        "collector_tipping_age.png",
        "dealer_vs_owner.png",
        "price_per_mile_by_drivetrain.png",
        "state_model_premium.png",
        "title_condition_mismatch.png",
    ]
    assert all((charts_dir() / name).stat().st_size > 0 for name in pngs)


def test_run_analysis_without_warehouse_tells_you_to_run_the_pipeline(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv(DUCKDB_PATH_ENV, str(tmp_path / "missing.duckdb"))
    monkeypatch.setenv(REPORTS_DIR_ENV, str(tmp_path / "reports"))

    assert run_analysis() == EXIT_NO_WAREHOUSE
    assert PIPELINE_NOT_RUN in capsys.readouterr().out


def test_run_analysis_writes_the_report(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(REPORTS_DIR_ENV, str(tmp_path / "reports"))
    database = tmp_path / "data" / "processed" / "vehicles.duckdb"
    database.parent.mkdir(parents=True)
    monkeypatch.setenv(DUCKDB_PATH_ENV, str(database))

    with duckdb.connect(str(database)) as connection:
        _empty_listings(connection)

    assert run_analysis() == EXIT_OK
    output = capsys.readouterr().out
    assert analysis_report_path().is_file()
    assert str(analysis_report_path()) in output or "Wrote" in output


def test_analysis_not_run_message_is_actionable():
    assert "docker compose run --rm analysis" in ANALYSIS_NOT_RUN
