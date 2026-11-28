"""下载评测数据集到 data/raw/（不入库）。

用法:
    python data/download.py            # 下载全部
    python data/download.py conll04    # 只下载指定数据集

每个文件下载后校验 SHA-256，保证实验用的数据与论文一致。
"""
from __future__ import annotations

import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

RAW = Path(__file__).resolve().parent / "raw"

# (数据集, 文件名, URL, SHA-256)
FILES = [
    ("conll04", "conll04_train.json",
     "https://lavis.cs.hs-rm.de/storage/spert/public/datasets/conll04/conll04_train.json", 
     "65c52d5b6134c72c44277c74c5ecb354bf33aa352fc7b856edf6bda0bb436eea"),
    ("conll04", "conll04_dev.json",
     "https://lavis.cs.hs-rm.de/storage/spert/public/datasets/conll04/conll04_dev.json", 
     "3965a5110a79671fb74a78c0fd0113c4da6583c3833bd418c1ca414bb491e010"),
    ("conll04", "conll04_test.json",
     "https://lavis.cs.hs-rm.de/storage/spert/public/datasets/conll04/conll04_test.json", 
     "347f45cf181b5641d2373248a1af0592954415234f72536835dde1df1b504556"),
    ("conll04", "conll04_types.json",
     "https://lavis.cs.hs-rm.de/storage/spert/public/datasets/conll04/conll04_types.json", 
     "9244d21d2640430f03eda97f59ce3e0a28a766964b1c04683c80656b5e505ad8"),
    ("duie", "DuIE_2_0.zip",
     "https://dataset-bj.cdn.bcebos.com/qianyan/DuIE_2_0.zip", 
     "df223b18f3bd0fe19a61d18d7d59a22cd3f145c342c58470e93851bb4d1b40ed"),
    ("redocred", "dev_revised.json",
     "https://raw.githubusercontent.com/tonytan48/Re-DocRED/main/data/dev_revised.json", 
     "051ee1d057204a5d08ef5502beacdadf191245b5eaf0e29ec2c607cf002c016f"),
    ("redocred", "test_revised.json",
     "https://raw.githubusercontent.com/tonytan48/Re-DocRED/main/data/test_revised.json", 
     "ea673b7ef91e16510d7eb88863d3903e47318dc5653ef361266f27ae3b84723c"),
    ("redocred", "train_revised.json",
     "https://raw.githubusercontent.com/tonytan48/Re-DocRED/main/data/train_revised.json", 
     "c40a137a1c57f3e2daaf5ebf511eaa1518f9305ffaa3052d46271921a91826f2"),
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(dataset: str, name: str, url: str, digest: str | None) -> None:
    target = RAW / dataset / name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        print(f"下载 {url}")
        tmp = target.with_suffix(target.suffix + ".part")
        req = urllib.request.Request(url, headers={"User-Agent": "makg-data-downloader"})
        with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as out:
            for block in iter(lambda: resp.read(1 << 20), b""):
                out.write(block)
        tmp.rename(target)
    actual = sha256(target)
    if digest is None:
        print(f"  {dataset}/{name} sha256={actual}")
    elif actual != digest:
        raise SystemExit(f"校验失败: {target}\n  期望 {digest}\n  实际 {actual}")
    else:
        print(f"  {dataset}/{name} 校验通过")
    if name.endswith(".zip"):
        marker = target.parent / ".unzipped"
        if not marker.exists():
            with zipfile.ZipFile(target) as zf:
                for info in zf.infolist():
                    # 防止压缩包内的路径穿越
                    dest = (target.parent / info.filename).resolve()
                    if not str(dest).startswith(str(target.parent.resolve())):
                        raise SystemExit(f"压缩包含非法路径: {info.filename}")
                zf.extractall(target.parent)
            marker.touch()


def main() -> None:
    wanted = set(sys.argv[1:])
    for dataset, name, url, digest in FILES:
        if wanted and dataset not in wanted:
            continue
        fetch(dataset, name, url, digest)


if __name__ == "__main__":
    main()
