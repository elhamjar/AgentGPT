from studio import plates


def test_segments_group_same_set_and_cast():
    lines = [dict(start=0.15, bg="strand_nacht", cast=["juna", "bolt"]), dict(start=4.0, bg="strand_nacht", cast=["juna", "bolt"]),
             dict(start=9.0, bg="hoehle", cast=["juna", "bolt"]), dict(start=12.0, bg="hoehle", cast=["juna"])]
    segs = plates.segments(lines, 15.0)
    assert segs == [(0.0, 9.0, "strand_nacht", ("juna", "bolt"), [0, 1]), (9.0, 12.0, "hoehle", ("juna", "bolt"), [2]),
                    (12.0, 15.0, "hoehle", ("juna",), [3])]


def test_job_leaves_out_the_narrator(story):
    tl = {"story": story, "duration": 2.0, "amp": [0.5] * 60,
          "lines": [dict(kind="hook", speaker="erzaehler", bg="strand_nacht", cast=["juna"], mood="tense", start=0.15, end=1.5)]}
    job = plates.job_for(tl, (540, 960), 12)
    assert "erzaehler" not in job["characters"] and job["segments"][0][2] == "strand_nacht" and job["res"] == [540, 960]
