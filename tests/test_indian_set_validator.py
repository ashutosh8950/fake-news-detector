from pathlib import Path

from experiments.phase_c.indian_set.validate_set import validate


def test_validator_accepts_valid_tiny_set(tmp_path: Path):
    path = tmp_path / "valid.csv"
    path.write_text(
        "id,text,label,source_name,url,date,language,notes\n"
        + "1,"
        + (" factual report word" * 40)
        + ",real,Outlet,https://example.test/1,2025-01-01,en,[group:mainstream_real]\n",
        encoding="utf-8",
    )
    assert validate(path) == 0


def test_validator_reports_duplicate_and_bad_label(tmp_path: Path):
    path = tmp_path / "bad.csv"
    path.write_text(
        "id,text,label,source_name,url,date,language,notes\n"
        "1,Same text,real,Outlet,https://example.test/1,2025-01-01,en,\n"
        "2, same   text ,maybe,Outlet,,2025-01-01,en,\n",
        encoding="utf-8",
    )
    assert validate(path) == 1


def test_validator_accepts_configured_minimum_word_count(tmp_path: Path):
    path = tmp_path / "short.csv"
    path.write_text(
        "id,text,label,source_name,url,date,language,notes\n"
        "1,A short factual report,real,Outlet,https://example.test/1,2025-01-01,en,\n",
        encoding="utf-8",
    )
    assert validate(path) == 1
    assert validate(path, min_words=3) == 0
