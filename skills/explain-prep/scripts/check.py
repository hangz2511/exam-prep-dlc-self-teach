"""Check explanation cards against the exam-prep point catalogue."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

DEPTH = {"辨认": 1, "简答": 2, "大题": 3}
DEFAULT_SCORE = {"辨认": 3, "简答": 7, "大题": 10}
IN_SCOPE = "考内"


def front_matter(text):
    """Parse the leading key: value block. Body is kept under _body."""
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    meta = {}
    for line in parts[1].strip().splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            if key.strip():
                meta[key.strip()] = value.strip()
    meta["_body"] = parts[2]
    return meta


def key_of(meta):
    """A card binds one point by its id. `action` is the old field name."""
    value = meta.get("point", meta.get("action"))
    return str(value) if value not in (None, "") else ""


def read_cards(folder):
    cards, broken = {}, []
    for path in sorted(Path(folder).glob("*.md")):
        meta = front_matter(path.read_text(encoding="utf8"))
        key = key_of(meta)
        if not key:
            broken.append(path.name + "：缺 point")
            continue
        if key in cards:
            broken.append(key + "：同时绑在 " + cards[key]["_file"] + " 和 " + path.name)
            continue
        meta["_file"] = path.name
        cards[key] = meta
    return cards, broken


def middle_steps(body):
    if "## 中间步" not in body:
        return ""
    tail = body.split("## 中间步", 1)[1]
    if "\n## " in tail:
        tail = tail.split("\n## ", 1)[0]
    return tail.strip()


def row(point, topic, state, detail):
    return {"point": point, "topic": topic, "state": state, "detail": detail}


def check_card(point, topic, card):
    depth = card.get("depth", "")
    if depth not in DEPTH:
        return [row(point, topic, "档位无效", "depth=" + (depth or "空"))]
    try:
        score = int(card.get("score", DEFAULT_SCORE[depth]))
    except ValueError:
        return [row(point, topic, "分值无效", "score=" + str(card.get("score")))]
    if score >= 8 and depth != "大题":
        return [row(point, topic, "深度不足", "声明 " + str(score) + " 分，只写到" + depth)]
    if depth == "大题" and not middle_steps(card.get("_body", "")):
        return [row(point, topic, "缺中间步", "大题档的中间步一节为空")]
    return []


def in_scope(p):
    return p.get("scope") == IN_SCOPE and p.get("status", "有效") == "有效"


def audit(cards, points):
    """Every in-scope point needs a card deep enough for its score."""
    rows, known = [], {str(p["id"]): p for p in points}
    for p in points:
        if not in_scope(p):
            continue
        topic = p["chapter"] + " / " + p["name"]
        card = cards.get(str(p["id"]))
        if not card:
            rows.append(row("p" + str(p["id"]), topic, "缺卡", "考内考点没有对应卡"))
        else:
            rows.extend(check_card("p" + str(p["id"]), topic, card))
    for key, card in cards.items():
        p = known.get(key)
        if p is None:
            rows.append(row("p" + key, card["_file"], "孤儿卡", "绑定的考点不在目录里"))
        elif not in_scope(p):
            rows.append(
                row(
                    "p" + key,
                    card["_file"],
                    "范围外卡",
                    "考点为 " + str(p.get("scope")) + " / " + str(p.get("status")),
                )
            )
    return rows


def load_points(args):
    if args.points:
        data = json.loads(Path(args.points).read_text(encoding="utf8"))
        return data["points"] if isinstance(data, dict) else data
    if not args.root:
        raise SystemExit("需要 --points 或 --root")
    prep = Path(__file__).resolve().parents[2] / "exam-prep" / "scripts" / "prep.py"
    if not prep.is_file():
        raise SystemExit("找不到 exam-prep 的 prep.py，请用 --points 传 point list --json 的结果")
    proc = subprocess.run(
        [sys.executable, str(prep), "--dir", args.root, "point", "list", "--json"],
        capture_output=True,
    )
    if proc.returncode != 0:
        raise SystemExit("prep point list 失败：" + proc.stderr.decode("utf8", "replace")[:300])
    data = json.loads(proc.stdout.decode("utf8"))
    return data["points"] if isinstance(data, dict) else data


def main():
    ap = argparse.ArgumentParser(description="检查讲解卡的覆盖与深度")
    ap.add_argument("--cards", required=True, help="讲解卡目录")
    ap.add_argument("--points", help="prep point list --json 的导出文件")
    ap.add_argument("--root", help="课程目录，直接调用 exam-prep 的 prep.py")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    cards, broken = read_cards(args.cards)
    rows = audit(cards, load_points(args))

    if args.json:
        print(json.dumps({"broken": broken, "rows": rows}, ensure_ascii=False, indent=2))
    else:
        if broken:
            print("卡文件有问题：")
            for item in broken:
                print("- " + item)
            print()
        if not rows:
            print("全部考内考点都有卡，且档位与声明分值一致。")
        else:
            print("|考点|名称|状态|说明|")
            print("|---|---|---|---|")
            for item in rows:
                print("|{point}|{topic}|{state}|{detail}|".format(**item))
            print()
            print("共 " + str(len(rows)) + " 处需要处理。")
    return 1 if rows or broken else 0


if __name__ == "__main__":
    sys.exit(main())
