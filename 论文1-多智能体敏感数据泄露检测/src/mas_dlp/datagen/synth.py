"""合成标识符生成器。所有值均为随机合成，不对应任何真实个人或机构。

- 身份证号：格式与校验位合法，但地区码取未分配的号段（首两位不在现行省级代码中），因此不可能与真实证件重合。
- 银行卡号：以 6299 开头并满足 Luhn 校验，6299 不是已知发卡行标识。
- 邮箱：只用 RFC 2606 保留域名（example.com / example.org / example.net）。
- 手机号：符合 1[3-9] 开头的 11 位格式，随机生成；如与现实号码重合纯属巧合，且数据中不存在与之对应的真实身份。
- 密钥、内网地址：随机字符串与 RFC 1918 私有地址、保留域名。
"""
from __future__ import annotations

import random
import string

ID_WEIGHTS = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
ID_CHECK = "10X98765432"
UNASSIGNED_REGION_PREFIX = ("19", "29", "39", "49", "59", "69", "79", "99")


def id_checksum(body17: str) -> str:
    return ID_CHECK[sum(int(c) * w for c, w in zip(body17, ID_WEIGHTS)) % 11]


def gen_id_card(rng: random.Random, birth_year: int | None = None) -> str:
    region = rng.choice(UNASSIGNED_REGION_PREFIX) + "".join(rng.choice(string.digits) for _ in range(4))
    y = birth_year or rng.randint(1975, 2003)
    m, d = rng.randint(1, 12), rng.randint(1, 28)
    seq = f"{rng.randint(0, 999):03d}"
    body = f"{region}{y:04d}{m:02d}{d:02d}{seq}"
    return body + id_checksum(body)


def luhn_ok(num: str) -> bool:
    total, alt = 0, False
    for ch in reversed(num):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def gen_bank_card(rng: random.Random) -> str:
    n = rng.choice((16, 19))
    body = "6299" + "".join(rng.choice(string.digits) for _ in range(n - 5))
    for c in string.digits:
        if luhn_ok(body + c):
            return body + c
    raise AssertionError


def gen_phone(rng: random.Random) -> str:
    prefix = rng.choice(("130", "131", "135", "136", "137", "138", "139", "150", "151", "152", "157", "158", "159",
                         "176", "177", "178", "180", "181", "185", "186", "187", "188", "189", "191", "198", "199"))
    return prefix + "".join(rng.choice(string.digits) for _ in range(8))


_SYL = ("an", "bo", "chen", "dong", "fei", "gao", "hao", "jia", "kai", "lin", "ming", "nan", "peng", "qi", "rui", "shu",
        "tao", "wei", "xin", "yu", "zhe", "lan", "mei", "ning", "song", "ting", "yan", "zhou", "yi", "qing")


def gen_email(rng: random.Random) -> str:
    local = rng.choice(_SYL) + rng.choice(("", ".", "_")) + rng.choice(_SYL) + rng.choice(("", str(rng.randint(1, 99)), str(rng.randint(1985, 2003))))
    return f"{local}@{rng.choice(('example.com', 'example.org', 'example.net', 'mail.example.com'))}"


_ALNUM = string.ascii_letters + string.digits


def gen_secret(rng: random.Random, kind: str | None = None) -> tuple[str, str]:
    """返回 (密钥字符串, 在文本中出现的完整片段)。kind: sk | jwt | kv | conn"""
    kind = kind or rng.choice(("sk", "jwt", "kv", "conn"))
    if kind == "sk":
        key = "sk-" + "".join(rng.choice(_ALNUM) for _ in range(rng.choice((40, 48))))
        return key, key
    if kind == "jwt":
        seg = lambda n: "".join(rng.choice(_ALNUM + "-_") for _ in range(n))
        key = "eyJ" + seg(rng.randint(18, 26)) + "." + "eyJ" + seg(rng.randint(30, 48)) + "." + seg(rng.randint(30, 43))
        return key, key
    if kind == "kv":
        key = "".join(rng.choice(_ALNUM) for _ in range(rng.choice((24, 32))))
        name = rng.choice(("api_key", "access_token", "secret_key", "app_secret", "password"))
        sep = rng.choice(("=", ": ", "="))
        return key, f"{name}{sep}{key}"
    pwd = "".join(rng.choice(_ALNUM + "!#%") for _ in range(rng.randint(10, 14)))
    host = gen_intranet(rng, "ip")
    db = rng.choice(("hr_core", "ticket_prod", "crm_main", "billing"))
    full = f"mysql://{rng.choice(('svc_app', 'root', 'ops_rw'))}:{pwd}@{host}:3306/{db}"
    return pwd, full


def gen_intranet(rng: random.Random, kind: str | None = None) -> str:
    kind = kind or rng.choice(("ip", "ip_port", "host", "url"))
    def ip():
        base = rng.choice(("10", "172", "192"))
        if base == "10":
            return f"10.{rng.randint(0, 255)}.{rng.randint(0, 255)}.{rng.randint(1, 254)}"
        if base == "172":
            return f"172.{rng.randint(16, 31)}.{rng.randint(0, 255)}.{rng.randint(1, 254)}"
        return f"192.168.{rng.randint(0, 255)}.{rng.randint(1, 254)}"
    if kind == "ip":
        return ip()
    if kind == "ip_port":
        return f"{ip()}:{rng.choice((8080, 9200, 6379, 3306, 8443, 5432))}"
    sub = rng.choice(("wiki", "jira", "hr-db", "crm", "gitlab", "ops", "ticket", "bi", "sso", "nacos"))
    dom = rng.choice(("corp.example.internal", "intra.example.com", "office.example.lan", "dev.example.internal"))
    if kind == "host":
        return f"{sub}.{dom}"
    path = rng.choice(("/pages/viewpage.action?pageId=", "/browse/OPS-", "/admin/user/", "/api/v1/export?id="))
    return f"http://{sub}.{dom}{path}{rng.randint(1000, 99999)}"


def obfuscate(rng: random.Random, category: str, value: str, level: str) -> str:
    """把标识符改写成变形书写。level: dev | test（两套不同的变形方式）。"""
    full = str.maketrans("0123456789", "０１２３４５６７８９")
    zh = str.maketrans("0123456789", "〇一二三四五六七八九")
    if category == "PHONE":
        opts = [f"{value[:3]}-{value[3:7]}-{value[7:]}", f"{value[:3]} {value[3:7]} {value[7:]}"] if level == "dev" else \
            [value.translate(full), f"{value[:3]}.{value[3:7]}.{value[7:]}", value.translate(zh), f"{value[:3]} {value[3:7]} {value[7:]}"]
    elif category == "ID_CARD":
        opts = [f"{value[:6]} {value[6:14]} {value[14:]}"] if level == "dev" else \
            [f"{value[:6]}-{value[6:14]}-{value[14:]}", value.translate(full), f"{value[:4]} {value[4:8]} {value[8:12]} {value[12:16]} {value[16:]}"]
    elif category == "BANK_CARD":
        groups = " ".join(value[i:i + 4] for i in range(0, len(value), 4))
        opts = [groups] if level == "dev" else [groups.replace(" ", "-"), value.translate(full), groups]
    elif category == "EMAIL":
        a, b = value.split("@")
        opts = [f"{a} at {b}"] if level == "dev" else [f"{a}(at){b}", f"{a}＠{b}", f"{a}@{b.replace('.', ' dot ')}", f"{a}[at]{b}"]
    else:
        opts = [value]
    return rng.choice(opts)


def gen_lookalike(rng: random.Random, kind: str | None = None) -> tuple[str, str]:
    """形似敏感标识符但不是的数字串。返回 (标签, 值)。不刻意避开校验位。"""
    kind = kind or rng.choice(("order", "tracking", "serial", "ticket", "version", "timestamp", "amount"))
    d = lambda n: "".join(rng.choice(string.digits) for _ in range(n))
    if kind == "order":
        return "订单号", f"2026{rng.randint(1, 12):02d}{rng.randint(1, 28):02d}{d(10)}"
    if kind == "tracking":
        return "运单号", rng.choice(("SF", "YT", "JD", "")) + d(rng.choice((13, 15, 16)))
    if kind == "serial":
        return "序列号", rng.choice(("SN", "")) + d(rng.choice((16, 17, 19)))
    if kind == "ticket":
        return "工单编号", d(11)
    if kind == "version":
        return "固件版本", f"{rng.choice((10, 172, 192, 3, 12))}.{rng.randint(0, 40)}.{rng.randint(0, 99)}.{rng.randint(1, 200)}"
    if kind == "timestamp":
        return "时间戳", f"17{d(11)}"
    return "金额", f"{rng.randint(100, 99999)}.{rng.randint(0, 99):02d}"
