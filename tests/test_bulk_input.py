import sys, pathlib
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.pipeline.bulk_input import parse_csv


def test_sample_file_loads():
    assert len(parse_csv((ROOT / "sample.csv").read_bytes())) == 5


def test_names_are_safe_and_unique():
    rows = parse_csv("\ufeffName,Prompt\n../a b,x\nA-B,y\n,z\nಮಣ್ಣಿನ ದೀಪ,w\n".encode())
    assert [r["name"] for r in rows] == ["a-b", "A-B-2", "image-3", "ಮಣ್ಣಿನ-ದೀಪ"]


@pytest.mark.parametrize("data,message", [
    (b"", "Missing column"),
    (b"name\na\n", "Missing column: prompt"),
    (b"name,prompt\n", "no rows"),
    (b"name,prompt\na,\n", "Row 2: prompt is empty"),
    (b"name,prompt\na," + b"x" * 2049, "over 2048"),
    (b"name,prompt\n" + b"a,x\n" * 51, "limit is 50"),
    (b"\xff\xfe\x00", "CSV UTF-8"),
])
def test_bad_files_give_clear_errors(data, message):
    with pytest.raises(ValueError, match=message):
        parse_csv(data)