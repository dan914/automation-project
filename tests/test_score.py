from aivtuber.score.quality import compute_Q

def test_compute_Q():
    r = {"type":"subtitle", "text":"오늘은 잡담 가자", "meta":{"is_manual_sub":True}}
    Q = compute_Q(r, {"manual_sub":1.0,"auto_sub":0.6,"chat_base":0.7})
    assert 0 <= Q <= 1