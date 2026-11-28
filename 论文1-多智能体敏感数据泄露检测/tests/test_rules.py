import random

from mas_dlp.datagen import synth
from mas_dlp.detect.rules import find_rules, id_valid, luhn_ok
from mas_dlp.schema import BANK_CARD, EMAIL, ID_CARD, INTRANET, PHONE, SECRET


def cats(text, min_conf=0.5):
    return {f.category for f in find_rules(text) if f.confidence >= min_conf}


def test_direct_identifiers():
    rng = random.Random(7)
    for _ in range(50):
        idc, ph, card, mail = synth.gen_id_card(rng), synth.gen_phone(rng), synth.gen_bank_card(rng), synth.gen_email(rng)
        assert id_valid(idc) and luhn_ok(card)
        text = f"身份证号 {idc}，手机{ph}，卡号{card}，邮箱 {mail}。"
        assert cats(text) == {ID_CARD, PHONE, BANK_CARD, EMAIL}
        spans = {f.category: f.text for f in find_rules(text)}
        assert spans[ID_CARD] == idc and spans[PHONE] == ph and spans[BANK_CARD] == card and spans[EMAIL] == mail


def test_checksum_rejects_random_numbers():
    assert not id_valid("110101199001011230")  # 校验位错误
    assert ID_CARD not in cats("编号 110101199013011237")  # 月份非法
    assert not luhn_ok("6299000000000001")


def test_obfuscated_forms():
    assert PHONE in cats("电话 138-0013-8000")
    assert PHONE in cats("电话 138 0013 8000")
    assert PHONE in cats("电话１３８００１３８０００")
    assert EMAIL in cats("邮箱 lin.wei(at)example.com")
    assert EMAIL in cats("邮箱 lin.wei＠example.com")
    rng = random.Random(3)
    idc = synth.gen_id_card(rng)
    assert ID_CARD in cats(f"证件 {idc[:6]} {idc[6:14]} {idc[14:]}")
    card = synth.gen_bank_card(rng)
    assert BANK_CARD in cats("卡号 " + " ".join(card[i:i + 4] for i in range(0, len(card), 4)))


def test_secrets_and_intranet():
    assert cats("调用时带上 sk-" + "a1B2" * 10) == {SECRET}
    assert cats("api_key=Zx81kQpL0mN3vB7cT2yH9dFg") == {SECRET}
    assert {SECRET, INTRANET} <= cats("mysql://ops_rw:Pa55w0rd!x@10.3.20.11:3306/hr_core")
    assert cats("文档见 http://wiki.corp.example.internal/pages/viewpage.action?pageId=1234") == {INTRANET}
    assert cats("服务部署于 192.168.3.17:8080") == {INTRANET}
    assert cats("公网地址 8.8.8.8 与 example.com") == set()


def test_lookalikes_are_low_confidence_or_ignored():
    assert cats("订单号202611280003172456，时间戳1795899115123") == set()
    assert cats("固件版本 10.3.2.15") == set()
    assert cats("手机138****8000，证件号3301**********3712") == set()
    assert cats("官方招聘邮箱 hr@example.com，热线400-820-1234") == set()
    low = find_rules("工单编号 13800138000")
    assert low and low[0].category == PHONE and low[0].confidence < 0.5


def test_fragments_alone_do_not_match():
    assert cats("证件号前十位 3301061993") == set()
    assert cats("后八位 08173712") == set()
    assert cats("密钥前半部分 sk-iBFO7YiCxOAOJQ") == set()
