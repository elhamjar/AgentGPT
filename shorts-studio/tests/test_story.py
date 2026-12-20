import copy

import pytest

from studio import animate, story as story_mod


def test_bundled_story_shape(story):
    lv = story_mod.levels(story)
    assert len(story["episodes"]) == 7
    assert story_mod.depth(story) == 3
    assert sorted(lv.values()) == [0, 1, 1, 2, 2, 2, 2]
    endings = [e for e, ep in story["episodes"].items() if ep.get("ending")]
    assert len(endings) == 4
    for ep in story["episodes"].values():
        for sc in ep["scenes"]:
            assert sc["bg"] in animate.BACKGROUNDS
            assert sc.get("mood", "mysterious") in ("mysterious", "tense", "happy", "sad", "epic")
        words = sum(len(sc["text"].split()) for sc in ep["scenes"]) + len(ep["hook"].split())
        assert 60 <= words <= 110, f"{ep['title']}: {words} Wörter – Folge wird zu kurz/lang"


@pytest.mark.parametrize("breakit, message", [
    (lambda s: s["episodes"]["e1"]["options"]["A"].update(next="fehlt"), "ins Leere"),
    (lambda s: s["episodes"]["e2a"]["options"]["A"].update(next="e1"), "Zyklus"),
    (lambda s: s["episodes"].update(extra=copy.deepcopy(s["episodes"]["e3aa"])), "nicht erreichbar"),
    (lambda s: s["episodes"]["e1"]["scenes"][0].update(speaker="niemand"), "unbekannter Sprecher"),
    (lambda s: s["episodes"]["e3aa"].pop("outro"), "outro"),
    (lambda s: s["characters"]["juna"].update(narrator=True), "narrator"),
])
def test_validation_errors(story, breakit, message):
    broken = copy.deepcopy(story)
    breakit(broken)
    with pytest.raises(ValueError, match=message):
        story_mod.validate(broken)


def test_generate_unavailable_without_env(monkeypatch, tmp_path):
    monkeypatch.delenv("STORY_MODEL", raising=False)
    assert not story_mod.available()
    with pytest.raises(RuntimeError):
        story_mod.generate("irgendwas", tmp_path / "x.json")
