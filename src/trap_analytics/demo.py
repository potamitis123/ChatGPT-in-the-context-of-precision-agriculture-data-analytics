"""Build the demo page: every question answered for every dataset, in one HTML file."""

import json
import tomllib
from pathlib import Path

import pandas as pd
from plotly.offline import get_plotlyjs

from .answer import CannotAnswer
from .data import clock_note, drop_filler, drop_readings, load_counts
from .interactive import script
from .questions import QUESTIONS

TEMPLATE = Path(__file__).with_name("demo_template.html")
MAX_ROWS = 300
# The page shows the same random traps each time it is built.
PARAMS = {"Q4": {"n_traps": 2, "seed": 0}, "Q5": {"seed": 0}}


def build(sources: list, data_dir, output) -> Path:
    """Answer all questions for every dataset and write the page.

    `sources` are CSV files, one per season, or one TOML file. In the TOML file, each [[dataset]]
    has a `label` and a `file`, and optionally `exclude` (readings to leave out), `notes`, `params`
    (arguments for single questions) and `other_season` (the label of the dataset to compare with).
    A line `about` at the top describes the data as a whole.
    """
    if [Path(source).suffix.lower() for source in sources] == [".toml"]:
        config = tomllib.loads(Path(sources[0]).read_text(encoding="utf-8"))
    else:
        config = {"dataset": describe(sources, Path(data_dir))}
    page = {
        "questions": [
            {"id": question.id, "title": question.title, "prompt": question.prompt}
            for question in QUESTIONS.values()
        ],
        "about": config.get("about", ""),
        "datasets": [
            _answer_all(dataset, config["dataset"], Path(data_dir)) for dataset in config["dataset"]
        ],
    }
    # "</" would end the script element that holds the JSON.
    payload = json.dumps(page, ensure_ascii=False, allow_nan=False).replace("</", "<\\/")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    html = TEMPLATE.read_text(encoding="utf-8")
    for name, content in {
        "__PLOTLY__": get_plotlyjs(), "__INTERACTIVE__": script(), "__PAGE_DATA__": payload
    }.items():  # fmt: skip
        html = html.replace(name, content)
    output.write_text(html, encoding="utf-8")
    return output


def describe(files: list, data_dir: Path) -> list[dict]:
    """Label each CSV file with its year, and compare it with the season before or, if none, after.

    Files of the same year are labelled with their names.
    """
    years = {file: load_counts(data_dir / file)["Timestamp"].dt.year.mode()[0] for file in files}
    files = sorted(years, key=years.get)
    labels = [
        Path(file).stem if list(years.values()).count(years[file]) > 1 else str(years[file])
        for file in files
    ]
    datasets = [{"label": label, "file": file} for label, file in zip(labels, files)]
    for number, dataset in enumerate(datasets):
        if len(datasets) > 1:
            dataset["other_season"] = labels[number - 1 if number else 1]
    return datasets


def _load(dataset: dict, data_dir: Path) -> tuple[pd.DataFrame, str]:
    data = load_counts(data_dir / dataset["file"])
    excluded = [(reading["trap"], reading["time"]) for reading in dataset.get("exclude", [])]
    return drop_filler(drop_readings(data, excluded))


def _answer_all(dataset: dict, datasets: list[dict], data_dir: Path) -> dict:
    data, filler_note = _load(dataset, data_dir)
    given = dataset.get("params", {})
    params = {id: PARAMS.get(id, {}) | given.get(id, {}) for id in QUESTIONS}
    if "other_season" in dataset:
        (other,) = (each for each in datasets if each["label"] == dataset["other_season"])
        for question in QUESTIONS.values():
            if question.compares_seasons:
                params[question.id]["other"] = _load(other, data_dir)[0]
    return {
        "label": dataset["label"],
        "summary": f"{data['Name'].nunique()} traps, {len(data):,} hourly readings, "
        f"{data['Counts'].sum():,.0f} insects, {data['Timestamp'].min():%d %b} to "
        f"{data['Timestamp'].max():%d %b %Y}",
        "notes": [
            *dataset.get("notes", []),
            *(note for note in (clock_note(data), filler_note) if note),
        ],
        "answers": {id: _answer(id, data, params[id]) for id in QUESTIONS},
    }


def _answer(question_id: str, data: pd.DataFrame, params: dict) -> dict:
    extra_note = params.pop("note", None)
    try:
        answer = QUESTIONS[question_id].answer(data, **params)
    except CannotAnswer as reason:
        return {"text": str(reason), "unanswered": True}
    return {
        "text": answer.text,
        "notes": [extra_note, *answer.notes] if extra_note else answer.notes,
        "figures": [
            {"caption": caption, "figure": json.loads(figure.to_json())}
            for caption, figure in answer.figures.items()
        ],
        "tables": [_table(caption, table) for caption, table in answer.tables.items()],
    }


def _table(caption: str, table: pd.DataFrame) -> dict:
    decimals = [5 if column in ("Lat", "Long") else 2 for column in table.columns]
    return {
        "caption": caption,
        "columns": [str(column) for column in table.columns],
        "numeric": [pd.api.types.is_numeric_dtype(dtype) for dtype in table.dtypes],
        "rows": [
            [_cell(value, places) for value, places in zip(row, decimals)]
            for row in table.head(MAX_ROWS).to_numpy(object)
        ],
        "total": len(table),
    }


def _cell(value, decimals: int) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "–"
    if isinstance(value, float) and not value.is_integer():
        return f"{value:.2g}" if abs(value) < 0.01 else f"{value:,.{decimals}f}"
    return str(int(value)) if isinstance(value, float) else str(value)
