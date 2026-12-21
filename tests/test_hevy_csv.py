import pytest
from app.integrations.hevy_csv import parse_hevy_csv

HEADER = ("title,start_time,end_time,description,exercise_title,superset_id,exercise_notes,"
          "set_index,set_type,weight_lbs,reps,distance_miles,duration_seconds,rpe\n")


def test_parses_lbs_export_into_api_shape():
    text = HEADER + (
        '"Push","19 Dec 2026, 10:00","19 Dec 2026, 11:05","","Bench Press (Barbell)","","",0,"warmup",95,10,,,\n'
        '"Push","19 Dec 2026, 10:00","19 Dec 2026, 11:05","","Bench Press (Barbell)","","",1,"normal",135,8,,,\n'
        '"Push","19 Dec 2026, 10:00","19 Dec 2026, 11:05","","Triceps Pushdown","","",0,"normal",50,12,,,\n'
    )
    [workout] = parse_hevy_csv(text)
    assert workout["id"].startswith("csv-")
    assert workout["start_time"] == "2026-12-19T10:00:00"
    assert workout["end_time"] == "2026-12-19T11:05:00"
    assert [e["title"] for e in workout["exercises"]] == ["Bench Press (Barbell)", "Triceps Pushdown"]
    bench = workout["exercises"][0]["sets"]
    assert [s["type"] for s in bench] == ["warmup", "normal"]
    assert bench[1]["weight_kg"] == pytest.approx(135 * 0.45359237, rel=1e-3)
    assert bench[1]["reps"] == 8


def test_same_input_gives_same_ids_so_reimport_is_idempotent():
    text = HEADER + '"Push","19 Dec 2026, 10:00","19 Dec 2026, 11:05","","Squat","","",0,"normal",200,5,,,\n'
    assert parse_hevy_csv(text)[0]["id"] == parse_hevy_csv(text)[0]["id"]


def test_kg_export_and_bom_are_supported():
    text = ("\ufefftitle,start_time,end_time,exercise_title,set_type,weight_kg,reps\n"
            '"Pull","2026-12-18 09:00:00","2026-12-18 10:00:00","Lat Pulldown","normal",60,10\n')
    [workout] = parse_hevy_csv(text)
    assert workout["exercises"][0]["sets"][0]["weight_kg"] == 60


@pytest.mark.parametrize("bad", ["", "   ", "a,b\n1,2\n"])
def test_rejects_files_that_are_not_hevy_exports(bad):
    with pytest.raises(ValueError):
        parse_hevy_csv(bad)


def test_unreadable_date_names_the_row():
    text = HEADER + '"Push","not a date","","","Squat","","",0,"normal",200,5,,,\n'
    with pytest.raises(ValueError, match="Row 2"):
        parse_hevy_csv(text)
