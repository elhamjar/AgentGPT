from studio import votes

OPTIONS = {"A": {"label": "Lumi befreien", "next": "x"}, "B": {"label": "Dem Nebelmann zuhören", "next": "y"}}


def test_parse_variants():
    for text, expected in [
        ("A", "A"), ("b", "B"), ("B!!!", "B"), ("a) weil Lumi süß ist", "A"), ("Option B", "B"),
        ("Team a 💪", "A"), ("🅰️", "A"), ("🅱", "B"), ("Ich bin für B", "B"), ("lumi befreien!!", "A"),
        ("Plan B natürlich", "B"),
    ]:
        assert votes.parse(text, OPTIONS) == expected, text


def test_ambiguous_or_no_vote():
    for text in ["A oder B?", "Was für eine Geschichte", "a lot of fun", "Ich bin für A, nicht B", ""]:
        assert votes.parse(text, OPTIONS) is None, text


def test_count_and_winner():
    counts = votes.count(["A", "B", "B!", "Option B", "egal", "A oder B"], OPTIONS)
    assert counts == {"A": 1, "B": 3}
    assert votes.winner(counts) == "B"
    assert votes.winner({"A": 2, "B": 2}, default="B") == "B"
    assert votes.winner({"A": 0, "B": 0}) == "A"
