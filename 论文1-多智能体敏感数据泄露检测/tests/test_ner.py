import json
from pathlib import Path

from mas_dlp.detect import ner

ROOT = Path(__file__).resolve().parents[1]


def test_decode_bio():
    tags = ["O", "B-NAME", "I-NAME", "O", "B-ORG", "I-ORG", "I-ORG", "B-ADDR"]
    assert ner.decode("", tags) == [("NAME", 1, 3), ("ORG", 4, 7), ("ADDR", 7, 8)]


def test_model_exists_and_is_small():
    assert ner.MODEL_PATH.exists()
    assert ner.MODEL_PATH.stat().st_size < 2_000_000


def test_recognizes_typical_entities():
    ents = {(lab, val) for lab, val, _, _ in ner.find_entities("候选人陈嘉树现居杭州市西湖区云栖路128号望江苑3幢502室，曾在星澜科技有限公司任职。")}
    assert ("NAME", "陈嘉树") in ents
    assert any(lab == "ADDR" and "云栖路128号" in val for lab, val in ents)
    assert any(lab == "ORG" and "星澜科技" in val for lab, val in ents)


def test_heldout_quality_recorded():
    res = json.loads((ROOT / "experiments" / "results" / "ner_eval.json").read_text(encoding="utf-8"))
    assert res["metrics"]["ALL"]["f1"] > 0.85
    assert res["infer_ms_per_sentence"] < 5
