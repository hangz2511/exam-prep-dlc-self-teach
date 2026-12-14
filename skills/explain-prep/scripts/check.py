"""Check explanation cards against the practice catalogue."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

DEPTH = {"辨认": 1, "简答": 2, "大题": 3}
DEFAULT_SCORE = {"辨认": 3, "简答": 7, "大题": 10}
TARGET = ("主练", "额外练习")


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


def read_cards(folder):
    cards, broken = {}, []
    for path in sorted(Path(folder).glob("*.md")):
        meta = front_matter(path.read_text(encoding="utf8"))
        action = meta.get("action")
        if not action:
            broken.append(path.name + "：缺 action")
            continue
        if action in cards:
            broken.append(action + "：同时绑在 " + cards[action]["_file"] + " 和 " + path.name)
            continue
        meta["_file"] = path.name
        cards[action] = meta
    return cards, broken


def middle_steps(body):
    if "## 中间步" not in body:
        return ""
    tail = body.split("## 中间步", 1)[1]
    if "\n## " in tail:
        tail = tail.split("\n## ", 1)[0]
    return tail.strip()


def row(action, topic, state, detail):
    return {"action": action, "topic": topic, "state": state, "detail": detail}


def check_card(action, topic, card):
    depth = card.get("depth", "")
    if depth not in DEPTH:
        return [row(action, topic, "档位无效", "depth=" + (depth or "空"))]
    try:
        score = int(card.get("score", DEFAULT_SCORE[depth]))
    except ValueError:
        return [row(action, topic, "分值无效", "score=" + str(card.get("score")))]
    if score >= 8 and depth != "大题":
        return [row(action, topic, "深度不足", "声明 " + str(score) + " 分，只写到" + depth)]
    if depth == "大题" and not middle_steps(card.get("_body", "")):
        return [row(action, topic, "缺中间步", "大题档的中间步一节为空")]
    return []


def audit(cards, actions):
    """Every main-practice action needs a card deep enough for its score."""
    rows, known = [], {a["id"]: a for a in actions}
    for a in actions:
        if a.get("scope") not in TARGET or a.get("retired"):
            continue
        topic = a["chapter"] + " / " + a["topic"]
        card = cards.get(a["id"])
        if not card:
            rows.append(row(a["id"], topic, "缺卡", "主练动作没有对应卡"))
        else:
            rows.extend(check_card(a["id"], topic, card))
    for action, card in cards.items():
        a = known.get(action)
        if a is None:
            rows.append(row(action, card["_file"], "孤儿卡", "绑定的动作不在目录里"))
        elif a.get("scope") not in TARGET or a.get("retired"):
            rows.append(
                row(action, card["_file"], "范围外卡", "动作范围为 " + str(a.get("scope")))
            )
    return rows


def load_actions(args):
    if args.actions:
        return json.loads(Path(args.actions).read_text(encoding="utf8"))
    if not args.root:
        raise SystemExit("需要 --actions 或 --root")
    try:
        out = subprocess.run(
            ["prep", "--course-root", args.root, "catalog", "show", "--json"],
            capture_output=True,
            check=True,
        ).stdout
    except FileNotFoundError:
        raise SystemExit("找不到 prep 命令，请用 --actions 导出动作清单")
    except subprocess.CalledProcessError as exc:
        raise SystemExit("prep 执行失败：" + exc.stderr.decode("utf8", "replace")[:300])
    return json.loads(out)


def main():
    ap = argparse.ArgumentParser(description="检查讲解卡的覆盖与深度")
    ap.add_argument("--cards", required=True, help="讲解卡目录")
    ap.add_argument("--actions", help="prep catalog show --json 的导出文件")
    ap.add_argument("--root", help="课程根，直接调用 prep")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    cards, broken = read_cards(args.cards)
    rows = audit(cards, load_actions(args))

    if args.json:
        print(json.dumps({"broken": broken, "rows": rows}, ensure_ascii=False, indent=2))
    else:
        if broken:
            print("卡文件有问题：")
            for item in broken:
                print("- " + item)
            print()
        if not rows:
            print("全部主练动作都有卡，且档位与声明分值一致。")
        else:
            print("|动作|考点|状态|说明|")
            print("|---|---|---|---|")
            for item in rows:
                print("|{action}|{topic}|{state}|{detail}|".format(**item))
            print()
            print("共 " + str(len(rows)) + " 处需要处理。")
    return 1 if rows or broken else 0


if __name__ == "__main__":
    sys.exit(main())
