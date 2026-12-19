from studio import captions


def test_limits_and_cta(story):
    for eid, ep in story["episodes"].items():
        yt = captions.build(story, eid, "youtube", "21.12. um 18:00 Uhr")
        assert len(yt["title"]) <= 100 and yt["title"].endswith("#Shorts")
        assert "<" not in yt["text"] and ">" not in yt["text"]
        ig = captions.build(story, eid, "instagram")
        assert len(ig["hashtags"]) <= 5 and len(ig["text"]) <= 2200
        tt = captions.build(story, eid, "tiktok")
        assert captions.AI_NOTE in tt["text"]
        if not ep.get("ending"):
            assert captions.CTA in ig["text"] and ep["options"]["B"]["label"] in ig["text"]


def test_long_title_is_cut(story):
    story = dict(story, title="X" * 120)
    assert len(captions.build(story, "e1", "youtube")["title"]) == 100
