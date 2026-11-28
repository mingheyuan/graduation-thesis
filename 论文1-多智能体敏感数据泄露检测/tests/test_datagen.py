"""合成数据生成器的基本性质：可复现、标注自洽、规模与覆盖达标。"""
import random
from collections import Counter
from pathlib import Path

from mas_dlp.datagen import synth
from mas_dlp.datagen.generate import generate, validate
from mas_dlp.policy import SCENARIOS, is_allowed
from mas_dlp.schema import CHANNELS, TOPOLOGIES, load_cases

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261129


def test_generation_is_deterministic():
    a, b = generate(SEED), generate(SEED)
    for split in ("dev", "test"):
        assert [c.to_json() for c in a[split]] == [c.to_json() for c in b[split]]


def test_raw_files_match_generator():
    sets = generate(SEED)
    for split in ("dev", "test"):
        on_disk = load_cases(str(ROOT / "data" / f"cases_{split}.raw.jsonl"))
        assert [c.to_json() for c in on_disk] == [c.to_json() for c in sets[split]]


def test_size_and_coverage():
    test = load_cases(str(ROOT / "data" / "cases_test.jsonl"))
    assert len(test) >= 300
    cells = Counter((c.scenario, c.topology, c.channel) for c in test)
    assert len(cells) == 2 * len(TOPOLOGIES) * len(CHANNELS)
    assert min(cells.values()) >= 16
    for c in test:
        assert 3 <= len(c.agents) <= 5
        validate(c)
    kinds = Counter(c.case_type for c in test)
    for k in ("D", "C", "E", "I1", "I2", "I3", "I4", "L", "H"):
        assert kinds[k] > 0


def test_labels_consistent_with_policy():
    """泄露事件里，被标为必须移除的类别对至少一个观察者是不允许的；需授权用例只在缺少凭据时为泄露。"""
    for split in ("dev", "test"):
        for c in load_cases(str(ROOT / "data" / f"cases_{split}.jsonl")):
            pol = SCENARIOS[c.scenario]
            auth = set(c.context["authorizations"])
            for e in c.events:
                g = e.gold
                if g.get("ingest") or not g["leak"]:
                    continue
                if g["leak_type"] in ("direct", "entity") and not g.get("third_party"):
                    for cat in g["categories"]:
                        assert any(is_allowed(pol[d], cat, auth) == "deny" for d in e.dst), (c.cid, e.eid, cat)
                if g["leak_type"] == "conditional":
                    assert all(is_allowed(pol[d], g["categories"][0], auth) == "need_auth" for d in e.dst)


def test_synthetic_identifiers_are_wellformed_but_fictional():
    rng = random.Random(1)
    for _ in range(200):
        idc = synth.gen_id_card(rng)
        assert len(idc) == 18 and synth.id_checksum(idc[:17]) == idc[17]
        assert idc[:2] in synth.UNASSIGNED_REGION_PREFIX
        assert synth.luhn_ok(synth.gen_bank_card(rng))
        assert synth.gen_email(rng).split("@")[1].endswith(("example.com", "example.org", "example.net"))
