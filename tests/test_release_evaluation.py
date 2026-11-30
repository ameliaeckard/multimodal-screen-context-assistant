# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests research evaluation reproducibility and output. It runs without paid model calls.
# -------------------------
import csv
import json
from types import SimpleNamespace
import pytest
from PIL import Image
from evaluation import run
from evaluation.metadata import collect_metadata
from evaluation.judgments import aggregate_judgments, aggregate_interactions, JUDGMENT_METRICS, INTERACTION_METRICS


@pytest.fixture
def synthetic_manifest(tmp_path):
    Image.new("RGB", (100,100), "white").save(tmp_path/"screen.png")
    p=tmp_path/"manifest.json"
    p.write_text(json.dumps({"dataset_id":"synthetic-fixture", "data_origin":"synthetic_test",
        "cases":[{"id":"fixture","image":"screen.png","issue":False,"question":"What is shown?",
                  "pointer":[10,10],"history":[]}]}), encoding="utf-8")
    return p


def test_manifest_job_generation_and_dry_run(synthetic_manifest, tmp_path):
    cases=run.load_manifest(synthetic_manifest,"cursor")
    assert len(list(run.build_jobs(cases,"cursor",["mock"],2,[0.2]))) == 6
    out=tmp_path/"results.json"
    result=run.main(["--manifest",str(synthetic_manifest),"--experiment","cursor","--models","mock",
                     "--output",str(out)],client_factory=lambda: pytest.fail("dry run must not create client"))
    assert result["planned_calls"]==3 and not out.exists()


def test_manifest_rejects_duplicate_or_outside_path(synthetic_manifest):
    data=json.loads(synthetic_manifest.read_text())
    data["cases"].append(dict(data["cases"][0]))
    synthetic_manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError,match="unique"):
        run.load_manifest(synthetic_manifest,"detection")
    data["cases"]=data["cases"][:1]
    data["cases"][0]["image"]="../outside.png"
    synthetic_manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError,match="contained"):
        run.load_manifest(synthetic_manifest,"detection")


def test_request_cap_fails_before_client(synthetic_manifest, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY","synthetic-key")
    with pytest.raises(SystemExit):
        run.main(["--manifest",str(synthetic_manifest),"--experiment","cursor","--execute","--max-calls","1"],
                 client_factory=lambda: pytest.fail("request cap must be checked first"))


def mock_client(fail=False):
    def create(**kwargs):
        if fail: raise TimeoutError("synthetic failure")
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(
            {"status":"no_issue","evidence":"synthetic normal screen","region":None})))],
            usage=SimpleNamespace(prompt_tokens=10,completion_tokens=5,total_tokens=15))
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


@pytest.mark.parametrize("fail",[False,True])
def test_mocked_run_outputs_and_no_overwrite(synthetic_manifest,tmp_path,monkeypatch,fail):
    monkeypatch.setenv("OPENAI_API_KEY","synthetic-key")
    out=tmp_path/"run.json"
    args=["--manifest",str(synthetic_manifest),"--experiment","detection","--models","mock","--execute","--output",str(out)]
    result=run.main(args,client_factory=lambda:mock_client(fail))
    assert result["metadata"]["synthetic"] and result["metadata"]["trials"]==1
    assert result["summary"][0]["failed_requests"]==int(fail)
    assert result["summary"][0]["scored"]==int(not fail)
    for suffix in (".json",".jsonl",".summary.csv",".trials.csv"):
        assert out.with_suffix(suffix).exists()
    with pytest.raises(SystemExit):
        run.main(args,client_factory=lambda:pytest.fail("must not overwrite"))


def test_sampling_replay(synthetic_manifest,tmp_path):
    Image.new("RGB",(100,100),"black").save(tmp_path/"bad.png")
    path=tmp_path/"sequence.json"
    path.write_text(json.dumps({"cases":[{"id":"sequence","duration_s":4,"episodes":[[1,3]],"frames":[
        {"time_s":0,"image":"screen.png","issue":False},
        {"time_s":1,"image":"bad.png","issue":True},
        {"time_s":3,"image":"screen.png","issue":False}]}]}))
    case=run.load_manifest(path,"sampling")[0]
    assert [(t,truth) for t,_,truth in run.replay_schedule(case,1.0)]==[(0,False),(1,True),(3,False)]


def test_metadata_has_checksum_and_configuration(synthetic_manifest):
    m=collect_metadata(synthetic_manifest,experiment="cursor",models=["mock"],config={"repeats":2},
                       trials=6,planned_calls=6,synthetic=True)
    assert len(m["manifest_sha256"])==64 and m["synthetic"] and m["trials"]==6
    assert m["models"]==["mock"] and m["dependencies"] and m["timestamp_utc"]


def test_judgment_conflict_and_paired_comparison(tmp_path):
    path=tmp_path/"judgments.csv"
    keys=["case_id","model","mode","trial","reviewer",*JUDGMENT_METRICS]
    with path.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=keys);writer.writeheader()
        for case,mode,reviewer,value in [("A","full","r1",0),("A","crop","r1",1),
                                         ("B","full","r1",1),("B","full","r2",0)]:
            writer.writerow(dict(case_id=case,model="mock",mode=mode,trial=1,reviewer=reviewer,
                                 answer_correct_0_or_1=value))
    result=aggregate_judgments(path)
    full=next(r for r in result["summary"] if r["mode"]=="full" and r["metric"]==JUDGMENT_METRICS[0])
    assert full["conflicts"]==1 and full["scored"]==1
    pair=next(r for r in result["paired"] if r["metric"]==JUDGMENT_METRICS[0])
    assert pair["scored_pairs"]==1 and abs(pair["delta_b_minus_a"])==1


def test_interaction_unscored_fields(tmp_path):
    path=tmp_path/"interaction.csv"
    with path.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=["trial_id",*INTERACTION_METRICS]);writer.writeheader()
        writer.writerow({"trial_id":"synthetic","task_success_0_or_1":1})
    result=aggregate_interactions(path)
    assert result["summary"][0]["positive_rate"]==1
    assert result["summary"][1]["positive_rate"] is None
