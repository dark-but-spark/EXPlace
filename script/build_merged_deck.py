#!/usr/bin/env python
"""把「第二部分（电路相关性）」与「方法 3（开局库）」合并成一份 5 页 deck。

理由：两者本来就是**同一条论证链**——观察（长跑漂向 df）→ 反例（短跑不能定方向）
→ 方向有效（heavy 开局 −2.8~−4.9%）→ 怎么落地（开局库 α 旋钮 + 接口）。

做法：不复制内容，只把已有 page 文件读进来、统一页脚与页码，再生成一份新 spec。
    deck_mine/merged/01..05.page
    deck_mine/第二部分_方向与开局库.pptd
原来的两份 deck 保持不动。

用法：
    python script/build_merged_deck.py
    python script/render_pptd.py --deck .local/创新实践/deck_mine \
        --spec 第二部分_方向与开局库.pptd --out .local/创新实践/第二部分_方向与开局库.pptx
"""

import os

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DECK = os.path.join(ROOT, ".local", "创新实践", "deck_mine")
SPEC = "第二部分_方向与开局库.pptd"
FOOTER = "第二部分｜方向与开局库"

# (源 page, 输出 slug)
PAGES = [
    ("corr/01_run.page", "01_longrun"),
    ("corr/02_shortrun.page", "02_shortrun"),
    ("corr/03_heavy.page", "03_heavy"),
    ("opening/01_idea.page", "04_opening"),
    ("opening/02_api.page", "05_api"),
]

THEME = {
    "version": "direction_opening",
    "title": "第二部分：方向与开局库",
    "size": [960, 540],
    "theme": {
        "colors": {"primary": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
                   "xlight": "#DEEBF7", "bg": "#F4F9FD", "text": "#262626",
                   "gray": "#595959", "red": "#C00000", "green": "#2E7D32"},
        "textStyles": {"pageTitle": {"fontSize": 24, "bold": True, "color": "$primary",
                                     "fontFamily": "微软雅黑"},
                       "body": {"fontSize": 13, "color": "$text", "lineHeight": 1.5,
                                "fontFamily": "微软雅黑"}},
        "tableStyles": {"default": {
            "cellStyle": {"fontSize": 13, "color": "$text", "align": ["center", "middle"]},
            "firstRowStyle": {"fill": {"type": "solid", "color": "$primary"},
                              "color": "#FFFFFF", "bold": True}}},
    },
}


def main():
    out_dir = os.path.join(DECK, "merged")
    os.makedirs(out_dir, exist_ok=True)
    names = []
    for i, (rel, slug) in enumerate(PAGES, start=1):
        spec = yaml.safe_load(open(os.path.join(DECK, rel), encoding="utf-8"))
        for el in spec.get("elements", []):
            if el.get("elementType") != "text":
                continue
            eid = el.get("elementId")
            if eid == "fl":
                el["content"]["text"] = FOOTER
            elif eid == "fr":
                el["content"]["text"] = str(i)
        name = f"merged/{i:02d}_{slug}.page"
        with open(os.path.join(DECK, name), "w", encoding="utf-8") as fh:
            yaml.safe_dump(spec, fh, allow_unicode=True, sort_keys=False, width=200)
        names.append(name)

    deck = dict(THEME)
    deck["pages"] = names
    with open(os.path.join(DECK, SPEC), "w", encoding="utf-8") as fh:
        yaml.safe_dump(deck, fh, allow_unicode=True, sort_keys=False, width=200)
    print("wrote", SPEC, "with", len(names), "pages")
    for n in names:
        print("  ", n)


if __name__ == "__main__":
    main()
