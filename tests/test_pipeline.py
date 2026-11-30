# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests frame selection and transcript alignment. The fixtures run locally.
# -------------------------
from src.pipeline import align_segments, frames_near, spread_frames, stamp

def test_align_segments():
    frames=[{"t": 2.0,"path":"first.jpg"},{"t":35.0,"path":"second.jpg"}]
    transcript=[{"start":1,"end":3,"text":"hello"}]
    chunks=align_segments(50, frames, transcript, segment_seconds=30)
    assert len(chunks)==2
    assert chunks[0]["speech"]=="hello"
    assert chunks[1]["frames"][0]["path"]=="second.jpg"

def test_find_near_timestamp():
    frames=[{"t":20,"path":"a"},{"t":40,"path":"b"}]
    assert frames_near("What happened at 00:38?",frames)[0]["path"]=="b"
    assert frames_near("What went wrong?",frames)==[]
    assert frames_near("What happened at 04:00?", frames) == []

def test_frame_limit_keeps_beginning_and_end():
    assert spread_frames(list(range(10)), 4) == [0, 3, 6, 9]
    assert spread_frames([0, 1], 1) == [0]

def test_stamp():
    assert stamp(125)=="02:05"
