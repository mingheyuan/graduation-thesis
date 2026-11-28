"""把长文本切分为若干文本块：优先在段落、句子边界处切分。"""
from __future__ import annotations

import re
from dataclasses import dataclass

_ABBR = "".join(rf"(?<!\b{a}\.)" for a in ("Mr", "Mrs", "Ms", "Dr", "Prof", "St", "Jr", "Sr", "vs", "No", "Gen", "Col", "Lt", "Sen", "Rep", "Gov", "[A-Z]"))
_SENT_END = re.compile(r"(?<=[。！？!?；;])\s*|" + _ABBR + r"(?<=\.)\s+(?=[A-Z\"'(\[])|\n+")


@dataclass
class Chunk:
    id: int
    text: str


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_END.split(text) if s and s.strip()]


def chunk_text(text: str, max_chars: int = 800) -> list[Chunk]:
    """按段落聚合句子，每块不超过 max_chars；单句超长时硬切。"""
    chunks: list[str] = []
    for para in re.split(r"\n\s*\n", text.strip()):
        para = para.strip()
        if not para:
            continue
        buf = ""
        for sent in split_sentences(para):
            while len(sent) > max_chars:
                if buf:
                    chunks.append(buf)
                    buf = ""
                chunks.append(sent[:max_chars])
                sent = sent[max_chars:]
            sep = "" if not buf else (" " if re.search(r"[A-Za-z0-9.,!?\"')]$", buf) else "")
            if buf and len(buf) + len(sep) + len(sent) > max_chars:
                chunks.append(buf)
                buf = sent
            else:
                buf = buf + sep + sent
        if buf:
            chunks.append(buf)
    return [Chunk(i, c) for i, c in enumerate(chunks)]
