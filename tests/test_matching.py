import csv
import io
import subprocess
import sys
from pathlib import Path

import pytest

from arabic_name_match import compare, is_match, normalize_arabic, skeleton, tokenize
from arabic_name_match.cli import main

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("a, b", [
    ("محمد بن عبدالله القحطاني", "Mohammed Abdullah Al-Qahtani"),
    ("MOHAMAD ABDULLA ALQAHTANI", "Muhammad bin Abdullah Al Qahtani"),
    ("Abdel Rahman Khaled", "عبد الرحمن خالد"),
    ("Abd Al Rahman Al Shehri", "Abdulrahman Al-Shehri"),
    ("Fahad Al-Dosari", "Fahd Aldossary"),
    ("مُحَمَّد عَبْدُالله", "محمد عبدالله"),
    ("مـحـمـد", "محمد"),
    ("Turki Al Saud", "تركي آل سعود"),
    ("Hatem Al-Faraj", "حاتم الفرج"),          # not in the lexicon: phonetic skeleton
    ("Thafer Al-Shahrani", "Dhafer Al-Shahrani"),
    ("Mohammed Al-Qahtani", "محمد عبدالله سعد القحطاني"),  # middle names omitted
])
def test_same_person(a, b):
    assert is_match(a, b), compare(a, b).as_dict()


@pytest.mark.parametrize("a, b", [
    ("Mohammed Saad Al-Ghamdi", "Mahmoud Saad Al-Ghamdi"),
    ("Saad Ali", "Saud Ali"),
    ("Ahmed Hassan", "Ahmad Hussain"),
    ("محمد عبدالله القحطاني", "محمد عبدالرحمن القحطاني"),
    ("Mohammed Abdullah Al-Qahtani", "Abdullah Mohammed Al-Qahtani"),  # father and son
    ("Turki Al-Rasheed", "Turki Al-Rashidi"),
    ("Hatem Al-Faraj", "Hazem Al-Faraj"),
    ("Bilal Al-Rajhi", "Hilal Al-Rajhi"),
    ("Mohammed Al-Zahrani", "Mohammed Al-Shahrani"),
])
def test_different_people(a, b):
    assert not is_match(a, b), compare(a, b).as_dict()


def test_tokenize_structure():
    assert [t.text for t in tokenize("Fahad bin Saad Al-Dosari")] == ["fahad", "saad", "dosari"]
    assert [t.text for t in tokenize("نورة بنت عبد الله آل سعود")] == ["نوره", "عبدالله", "سعود"]
    assert [t.text for t in tokenize("Ali Hassan")] == ["ali", "hassan"]  # 'Ali' keeps its 'al'


def test_normalize_arabic():
    assert normalize_arabic("أَحْمَد") == "احمد"
    assert normalize_arabic("فاطمة") == "فاطمه"
    assert normalize_arabic("عيسى") == "عيسي"


def test_skeleton_is_shared_across_scripts():
    assert skeleton("محمد", "ar") == skeleton("mohammed", "lat") == "mhmd"
    assert skeleton("يوسف", "ar") == skeleton("yousef", "lat")


def test_explanation():
    m = compare("Mohammed Saad", "Mahmoud Saad")
    assert m.score < 0.82 and "first names differ" in m.reasons
    d = m.as_dict()
    assert set(d) == {"score", "match", "tokens_a", "tokens_b", "pairs", "notes"}


def test_empty():
    assert compare("", "Mohammed").score == 0


def test_cli_compare(capsys):
    assert main(["compare", "محمد القحطاني", "Mohammed Al-Qahtani"]) == 0
    assert "SAME PERSON" in capsys.readouterr().out
    assert main(["compare", "Saad Ali", "Saud Ali"]) == 1


def test_cli_pairs(tmp_path, capsys):
    f = tmp_path / "p.csv"
    f.write_text("id,bank,hospital\n1,محمد القحطاني,Mohammed Al-Qahtani\n2,Saad Ali,Saud Ali\n", encoding="utf-8")
    main(["pairs", str(f), "--a", "bank", "--b", "hospital"])
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert [r["same_person"] for r in rows] == ["yes", "no"]


def test_benchmark_runs_and_beats_baselines():
    out = subprocess.run([sys.executable, str(ROOT / "benchmark" / "evaluate.py")],
                         capture_output=True, text=True, check=True).stdout
    line = next(x for x in out.splitlines() if x.startswith("| arabic-name-match"))
    accuracy = float(line.split("|")[3].strip().rstrip("%"))
    assert accuracy >= 95
