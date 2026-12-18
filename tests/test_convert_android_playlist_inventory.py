import json

import pytest

from tools.convert_android_playlist_inventory import convert_inventory, main
from who_sings_that.database.portable_playlists import parse_document


def entry(path, size=123):
    return {"relative_path": path, "size_bytes": size}


def test_keeps_source_rows_that_import_normalizes_to_one_reference():
    paths = [
        "disc1/Ｂjörk - All  Is Full of Love - Live.MP3",
        "disc2/bJÖRK - all is full of LOVE - LIVE.mp3",
        "disc2/Same Size - Different Song.mp3",
    ]
    raw, audit = convert_inventory({"files": [entry(path) for path in paths]}, "Legacy")
    assert json.loads(raw)["playlists"] == [
        {
            "name": "Legacy",
            "description": "",
            "includes": [],
            "songs": [
                {"artist": "Ｂjörk", "title": "All  Is Full of Love - Live"},
                {"artist": "bJÖRK", "title": "all is full of LOVE - LIVE"},
                {"artist": "Same Size", "title": "Different Song"},
            ],
        }
    ]
    assert len(parse_document(raw)["legacy"].songs) == 2
    assert audit == {
        "source_entries": 3,
        "portable_song_rows": 3,
        "distinct_import_references": 2,
        "duplicate_selections": [
            {
                "artist": "Ｂjörk",
                "title": "All  Is Full of Love - Live",
                "sources": [
                    {"entry": 1, "relative_path": paths[0]},
                    {"entry": 2, "relative_path": paths[1]},
                ],
            }
        ],
        "rejected": [],
    }


@pytest.mark.parametrize(
    ("bad_entry", "reason"),
    [
        (entry("folder/ - Title.mp3"), "Artist - Title"),
        (entry("folder/Artist - .mp3"), "Artist - Title"),
        (entry("Artist-Title.mp3"), "Artist - Title"),
        (entry("Artist - Title.flac"), "MP3 filename"),
        (entry("folder/../Artist - Title.mp3"), "relative file path"),
        (entry("/folder/Artist - Title.mp3"), "relative file path"),
        (entry("Artist - Title.mp3", True), "positive integer"),
        (entry("Artist - Title.mp3", 0), "positive integer"),
        (None, "relative file path"),
    ],
)
def test_reports_invalid_rows_and_keeps_valid_rows(bad_entry, reason):
    raw, audit = convert_inventory(
        {"files": [bad_entry, entry("Artist - Title.mp3")]}, "Legacy"
    )
    assert parse_document(raw)["legacy"].songs == {
        ("artist", "title"): ("Artist", "Title")
    }
    assert audit["source_entries"] == 2
    assert audit["portable_song_rows"] == 1
    (issue,) = audit["rejected"]
    assert issue["entry"] == 1
    assert issue["relative_path"] == (bad_entry["relative_path"] if bad_entry else None)
    assert reason in issue["reason"]


def test_requires_an_inventory_files_array():
    with pytest.raises(TypeError, match="files array"):
        convert_inventory({"files": {}}, "Legacy")


def test_cli_preserves_inventory_and_refuses_existing_output(
    tmp_path, monkeypatch, capsys
):
    inventory = tmp_path / "inventory.json"
    original = json.dumps({"files": [entry("Artist - Title.mp3")]})
    inventory.write_text(original, encoding="utf-8")
    output = tmp_path / "playlist.json"
    monkeypatch.setattr(
        "sys.argv", ["converter", str(inventory), str(output), "--name", "Legacy"]
    )
    main()
    assert json.loads(capsys.readouterr().out)["portable_song_rows"] == 1
    generated = output.read_bytes()
    assert parse_document(generated)["legacy"].name == "Legacy"
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    assert output.read_bytes() == generated
    assert inventory.read_text(encoding="utf-8") == original
