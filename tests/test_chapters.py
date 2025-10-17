from audiobook.chapters import write_metadata_file
from audiobook.types import Chapter


def test_metadata_file_contains_chapter_boundaries(tmp_path):
    chapters = [
        Chapter(index=0, title="One", text="", word_count=100),
        Chapter(index=1, title="Two", text="", word_count=150),
    ]
    timings = {
        0: (0, 120000),
        1: (121000, 180000),
    }
    metadata_path = tmp_path / "chapters.txt"
    write_metadata_file(metadata_path, chapters, timings)
    content = metadata_path.read_text(encoding="utf-8")
    assert "START=0" in content
    assert "END=120000" in content
    assert "title=Two" in content
