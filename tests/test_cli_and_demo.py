import json
import re

import numpy as np
import pandas as pd
import pytest
import soundfile

from trap_analytics import cli, demo
from trap_analytics.questions import QUESTIONS

CONFIG = """
about = "All traps catch the same species."

[[dataset]]
label = "All"
file = "traps.csv"
other_season = "Fewer"

[[dataset]]
label = "Fewer"
file = "traps.csv"
exclude = [{ trap = 213, time = 2023-06-02T03:00:00 }]
notes = ["One reading </script> is left out."]
[dataset.params.CQ4]
trap = 999
[dataset.params.CQ5]
trap_a = 301
note = "Uses trap 301."
"""


def test_answer_saves_one_page_per_question(csv, tmp_path, capsys):
    cli.main(["answer", str(csv), "q7", "CQ5", "Q1", "--save", str(tmp_path / "out")])
    assert "nocturnal" in capsys.readouterr().out
    assert {path.name for path in (tmp_path / "out").iterdir()} == {"Q7.html", "CQ5.html"}
    page = (tmp_path / "out" / "CQ5.html").read_text(encoding="utf-8")
    assert page.count('"caption": ') == 2


def test_answer_opens_the_plots_without_a_folder(csv, tmp_path, monkeypatch):
    opened = []
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli.webbrowser, "open", opened.append)
    cli.main(["answer", str(csv), "Q7"])
    assert opened == [(tmp_path / "output" / "Q7.html").as_uri()]


def test_audio_saves_images(tmp_path):
    soundfile.write(tmp_path / "tone.wav", np.sin(np.arange(8000)), 8000)
    cli.main(["audio", str(tmp_path / "tone.wav"), "--save", str(tmp_path / "out")])
    assert len(list((tmp_path / "out").glob("tone_*.png"))) == 3


def test_answer_accepts_parameters(csv, tmp_path, capsys):
    cli.main(["answer", str(csv), "CQ4", "--set", "trap=302", "--save", str(tmp_path)])
    assert "Trap 302 has" in capsys.readouterr().out


def test_filler_is_left_out_unless_asked_for(traps, tmp_path, capsys):
    data = traps[traps["Name"] != 400].copy()  # The Greek ones, whose times stay as they are.
    filler = (data["Name"] == 300) & (data["Timestamp"] < "2023-06-15")
    data.loc[filler, ["Counts", "Temperature"]] = 0, 20.0
    data.to_csv(tmp_path / "t.csv", index=False)
    command = ["answer", str(tmp_path / "t.csv"), "Q1", "--save", str(tmp_path)]

    cli.main(command)
    output = capsys.readouterr().out
    assert "left out because they look like filler" in output
    assert f"of {len(data) - filler.sum():,} trap-hours" in output
    cli.main([*command, "--keep-filler"])
    assert f"of {len(data):,} trap-hours" in capsys.readouterr().out


def test_other_season_reaches_only_the_question_that_needs_it(csv, tmp_path, capsys):
    command = ["answer", str(csv), "Q1", "CQ18", "--save", str(tmp_path)]
    cli.main([*command, "--other-season", str(csv)])
    output = capsys.readouterr().out
    assert "trap-hours" in output
    assert "Both datasets cover the same season." in output


def test_demo_page_from_csv_files_alone(traps, tmp_path, monkeypatch):
    monkeypatch.setattr(demo, "QUESTIONS", {id: QUESTIONS[id] for id in ("Q4", "CQ4", "CQ18")})
    for name, years in [("b", 5), ("a", 4), ("c", 7), ("d", 7)]:
        later = traps.assign(Timestamp=traps["Timestamp"] + pd.DateOffset(years=years))
        later.to_csv(tmp_path / f"{name}.csv", index=False)
    described = demo.describe(["b.csv", "a.csv", "c.csv", "d.csv"], tmp_path)
    assert [(d["label"], d["other_season"]) for d in described] == [
        ("2027", "2028"), ("2028", "2027"), ("c", "2028"), ("d", "c"),
    ]  # fmt: skip

    cli.main(["demo", str(tmp_path / "a.csv"), "--output", str(tmp_path / "index.html")])
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    page = json.loads(re.search(r'id="page-data">(.*?)</script>', html, re.DOTALL)[1])
    (only,) = page["datasets"]
    assert only["label"] == "2027"
    assert "28 Jun 2027" in only["summary"]
    assert only["answers"]["CQ4"]["text"].startswith("Trap 213 has")


def test_a_bad_file_stops_with_a_message(tmp_path):
    (tmp_path / "t.csv").write_text("Time,Counts\n1,2\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="missing the column"):
        cli.main(["answer", str(tmp_path / "t.csv"), "Q1"])


def test_unknown_question_is_refused(csv):
    with pytest.raises(SystemExit):
        cli.main(["answer", str(csv), "Q99"])


def test_agent_needs_consent_to_run_code(csv):
    with pytest.raises(SystemExit):
        cli.main(["ask", str(csv), "Q1"])


def test_demo_page_holds_every_answer(csv, tmp_path):
    (tmp_path / "datasets.toml").write_text(CONFIG, encoding="utf-8")
    output = demo.build([tmp_path / "datasets.toml"], tmp_path, tmp_path / "site" / "index.html")
    html = output.read_text(encoding="utf-8")
    page = json.loads(re.search(r'id="page-data">(.*?)</script>', html, re.DOTALL)[1])

    outside = r"<(?:script|link|img|iframe)[^>]*(?:src|href)="
    assert not re.search(outside, html.replace(json.dumps(page), ""))
    for dataset in page["datasets"]:
        for answer in dataset["answers"].values():
            shown = {key: value for key, value in answer.items() if key != "figures"}
            shown["captions"] = [chart["caption"] for chart in answer.get("figures", [])]
            assert not re.search("paper|chatgpt|matlab", json.dumps(shown), re.IGNORECASE)
    assert not re.search("paper|chatgpt|matlab", json.dumps(page["questions"]), re.IGNORECASE)

    assert page["about"] == "All traps catch the same species."
    every, fewer = page["datasets"]
    assert every["answers"]["CQ18"]["text"] == "Both datasets cover the same season."
    assert fewer["answers"]["CQ18"]["text"].endswith("only one was given.")
    assert set(every["answers"]) == set(QUESTIONS)
    for question in ("Q7", "CQ1"):
        assert every["answers"][question]["figures"][0]["figure"]["data"]
    assert fewer["notes"][0] == "One reading </script> is left out."
    assert "1 trap in Italy (-1 h)" in fewer["notes"][1]
    assert fewer["answers"]["CQ4"] == {
        "text": "Trap 999 is not in this dataset.",
        "unanswered": True,
    }
    assert fewer["answers"]["CQ5"]["notes"][0] == "Uses trap 301."
