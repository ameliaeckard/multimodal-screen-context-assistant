# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests research evaluation metrics. It uses known numerical examples.
# -------------------------
from evaluation.metrics import detection_metrics, episode_metrics, consistency, iou


def test_detection_metrics_do_not_count_failed_request_as_negative():
    rows = [{"truth": a, "prediction": b} for a,b in
            [(True,True), (False,False), (False,True), (True,False)]]
    rows.append({"truth": True, "prediction": None, "error": "Timeout"})
    result = detection_metrics(rows)
    assert result["trials"] == 5 and result["unscored"] == 1
    assert result["accuracy"] == result["precision"] == result["recall"] == result["f1"] == 0.5
    assert result["false_positive_rate"] == result["false_negative_rate"] == 0.5


def test_undefined_metrics_are_not_fabricated():
    assert detection_metrics([])["accuracy"] is None
    assert detection_metrics([{"truth": False, "prediction": False}])["recall"] is None


def test_localization_and_replay_metrics():
    assert iou([0,0,100,100], [0,0,100,100]) == 1
    assert iou([0,0,100,100], [100,100,200,200]) == 0
    assert iou(None, [0,0,100,100]) is None
    rows = [{"time_s": 3, "prediction": True}, {"time_s": 7, "prediction": False}]
    result = episode_metrics(rows, [[1,4],[6,8]])
    assert result["detected"] == result["missed"] == 1
    assert result["mean_replay_detection_delay_s"] == 2


def test_consistency_is_within_case():
    rows = [{"case_id": "a", "prediction": True}, {"case_id": "a", "prediction": False},
            {"case_id": "b", "prediction": True}, {"case_id": "b", "prediction": True}]
    assert consistency(rows) == {"pairs": 2, "agreement": 0.5}
