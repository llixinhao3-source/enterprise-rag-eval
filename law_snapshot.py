"""Convert two official HTML snapshots to article-level inputs."""

import html, json, re, sys
from pathlib import Path

SOURCES = [
    (
        "P",
        "中华人民共和国个人信息保护法",
        "https://www.cac.gov.cn/2021-08/20/c_1631050028355286.htm",
        74,
    ),
    (
        "C",
        "中华人民共和国著作权法",
        "https://www.gov.cn/guoqing/2021-10/29/content_5647633.htm",
        67,
    ),
]


def numeral(i):
    digits = "零一二三四五六七八九"
    a, b = divmod(i, 10)
    return (digits[a] if a > 1 else "") + ("十" if a else "") + (digits[b] if b else "")


def parse(folder):
    for key, title, url, total in SOURCES:
        source = (folder / url.split("/")[-1]).read_text()
        assert title in source
        rows = []
        for p in re.findall(r"<p\b[^>]*>(.*?)</p>", source, re.S | re.I):
            line = html.unescape(re.sub("<[^>]+>", "", p)).strip()
            if not line or re.match(r"^第\S+?[章节]\s", line):
                continue
            if line.startswith("第" + numeral(len(rows) + 1) + "条"):
                rows.append({"id": key + str(len(rows) + 1), "url": url, "text": line})
                if len(rows) == total:
                    break
            elif rows:
                rows[-1]["text"] += "\n" + line
        if len(rows) != total:
            raise ValueError((title, len(rows)))
        yield from rows


if __name__ == "__main__":
    rows = list(parse(Path(sys.argv[1])))
    Path("business/articles.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1) + "\n"
    )
