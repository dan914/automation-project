from aivtuber.utils.srt import parse_srt

def test_parse_srt_simple():
    s = "1\n00:00:01,000 --> 00:00:02,000\n안녕\n\n"
    out = parse_srt(s)
    assert out[0][0] == 1.0
    assert out[0][1] == "안녕"
