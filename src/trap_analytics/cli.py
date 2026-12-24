"""Command line: `trap-analytics --help`."""

import argparse
import ast
import sys
import webbrowser
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from . import agent, audio, demo, insectronics
from .answer import Answer, CannotAnswer
from .data import BadFile, clock_note, drop_filler, load_counts
from .interactive import save
from .questions import QUESTIONS


def main(argv: list[str] | None = None) -> None:
    args = _parser().parse_args(argv)
    try:
        args.run(args)
    except (BadFile, CannotAnswer, insectronics.InsectronicsError, FileNotFoundError) as error:
        sys.exit(str(error))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="trap-analytics", description=__doc__)
    commands = parser.add_subparsers(required=True, metavar="command")

    command = commands.add_parser("list", help="show the questions")
    command.set_defaults(run=_list)

    command = commands.add_parser("answer", help="answer questions from a CSV of trap readings")
    command.add_argument("data", help="CSV file")
    command.add_argument("questions", nargs="+", type=_question, metavar="ID", help="e.g. Q1 CQ4")
    command.add_argument("--save", metavar="FOLDER", help="save the plots, do not show them")
    command.add_argument(
        "--set",
        dest="params",
        action="append",
        default=[],
        type=_param,
        metavar="NAME=VALUE",
        help="change a parameter of the question, e.g. --set trap=263 for CQ4",
    )
    command.add_argument("--other-season", metavar="FILE", help="CSV of a second season, for CQ18")
    _add_keep_filler(command)
    command.set_defaults(run=_answer)

    command = commands.add_parser("demo", help="build the demo page")
    command.add_argument(
        "sources", nargs="+", metavar="FILE",
        help="CSV files, one per season, or a TOML file that describes the datasets",
    )  # fmt: skip
    command.add_argument("--data-dir", default=".", help="folder with the CSV files")
    command.add_argument("--output", default="demo/index.html")
    command.set_defaults(run=lambda a: print(demo.build(a.sources, a.data_dir, a.output)))

    command = commands.add_parser("ask", help="put a question to the LangChain agent")
    command.add_argument("data", help="CSV file")
    command.add_argument("question", help="a question ID or your own question")
    command.add_argument("--model", default="gpt-4")
    command.add_argument(
        "--allow-code-execution",
        action="store_true",
        required=True,
        help="required: the agent runs code written by the model on this computer",
    )
    _add_keep_filler(command)
    command.set_defaults(run=_ask)

    command = commands.add_parser("audio", help="plot a TreeVibes or wingbeat recording")
    command.add_argument("recording", help="mp3 or wav file")
    command.add_argument("--save", metavar="FOLDER", help="save the plots, do not show them")
    command.set_defaults(run=_audio)

    for name, run, description in [
        ("measurements", _measurements, "print a device's readings from the INSECTRONICS API"),
        ("files", _files, "download a device's recordings or images from the INSECTRONICS API"),
    ]:
        command = commands.add_parser(name, help=description)
        command.add_argument("device", help="device ID")
        command.add_argument("--from", dest="start", metavar="YYYY-MM-DD")
        command.add_argument("--to", dest="end", metavar="YYYY-MM-DD")
        if run is _files:
            command.add_argument("--folder", default="output/files")
        command.set_defaults(run=run)
    return parser


def _add_keep_filler(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--keep-filler",
        action="store_true",
        help="keep days with no insects and a constant temperature",
    )


def _load(args, path=None) -> pd.DataFrame:
    data = load_counts(path or args.data)
    if moved := clock_note(data):
        print(moved)
    if not args.keep_filler:
        data, note = drop_filler(data)
        if note:
            print(f"{note} Use --keep-filler to include them.")
    return data


def _question(text: str) -> str:
    if text.upper() not in QUESTIONS:
        raise argparse.ArgumentTypeError(f"unknown question {text!r}, see `trap-analytics list`")
    return text.upper()


def _param(text: str) -> tuple[str, object]:
    name, _, value = text.partition("=")
    if not name or not value:
        raise argparse.ArgumentTypeError(f"expected NAME=VALUE, got {text!r}")
    try:
        return name, ast.literal_eval(value)
    except (SyntaxError, ValueError):
        return name, value  # Text, such as the name of a trap.


def _list(args) -> None:
    for question in QUESTIONS.values():
        print(f"{question.id:4} {question.title}\n     {question.prompt}")


def _answer(args) -> None:
    data = _load(args)
    other = {"other": _load(args, args.other_season)} if args.other_season else {}
    for question_id in args.questions:
        extra = other if QUESTIONS[question_id].compares_seasons else {}
        print(f"\n{question_id}. {QUESTIONS[question_id].prompt}")
        try:
            answer = QUESTIONS[question_id].answer(data, **extra, **dict(args.params))
        except CannotAnswer as reason:
            print(reason)
            if QUESTIONS[question_id].compares_seasons and not other:
                print("Add the other season with --other-season.")
            continue
        _print(answer)
        _show_or_save(answer.figures, question_id, args.save)


def _print(answer: Answer) -> None:
    print(answer.text)
    for note in answer.notes:
        print(f"Note: {note}")
    for caption, table in answer.tables.items():
        print(f"\n{caption}")
        print(table.to_string(index=False, max_rows=20))


def _show_or_save(figures: dict, name: str, folder: str | None) -> None:
    """Write the figures of a question to one page; without a folder, also open it."""
    if not figures:
        return
    target = Path(folder or "output") / f"{name}.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    save(figures, target)
    print(f"\nPlots: {target}")
    if not folder:
        webbrowser.open(target.resolve().as_uri())


def _ask(args) -> None:
    question = QUESTIONS.get(args.question.upper())
    text = question.prompt if question else args.question
    print(agent.ask(_load(args).drop(columns="Logged"), text, model=args.model))


def _audio(args) -> None:
    figures = audio.plot_recording(*audio.read_audio(args.recording))
    if not args.save:
        plt.show()
        return
    target = Path(args.save)
    target.mkdir(parents=True, exist_ok=True)
    for number, figure in enumerate(figures.values(), 1):
        figure.savefig(target / f"{Path(args.recording).stem}_{number}.png", dpi=150)


def _measurements(args) -> None:
    print(insectronics.get_measurements(args.device, args.start, args.end).to_string())


def _files(args) -> None:
    for path in insectronics.download_files(args.device, args.folder, args.start, args.end):
        print(path)
