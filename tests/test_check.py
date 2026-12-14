import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills" / "explain-prep" / "scripts")
)

import check  # noqa: E402


def card(depth="大题", score="10", body="\n## 结论\nx\n\n## 中间步\n算式\n"):
    return {"depth": depth, "score": score, "_body": body, "_file": "x.md"}


def action(action_id="a1", scope="主练", retired=False):
    return {
        "id": action_id,
        "chapter": "章",
        "topic": "主题",
        "requirement": "要求",
        "scope": scope,
        "retired": retired,
    }


class Cards(unittest.TestCase):
    def test_front_matter(self):
        meta = check.front_matter("---\naction: a1\ndepth: 大题\n---\n\n## 结论\nx")
        self.assertEqual(meta["action"], "a1")
        self.assertEqual(meta["depth"], "大题")
        self.assertIn("## 结论", meta["_body"])
        self.assertEqual(check.front_matter("无头"), {})

    def test_read_cards_rejects_bad_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "a.md").write_text("---\naction: a1\n---\n", encoding="utf8")
            (folder / "b.md").write_text("---\naction: a1\n---\n", encoding="utf8")
            (folder / "c.md").write_text("没有头\n", encoding="utf8")
            cards, broken = check.read_cards(folder)
            self.assertEqual(list(cards), ["a1"])
            self.assertEqual(len(broken), 2)


class Depth(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(check.check_card("a1", "t", card()), [])

    def test_high_score_low_depth(self):
        got = check.check_card("a1", "t", card(depth="简答", score="10"))
        self.assertEqual(got[0]["state"], "深度不足")

    def test_big_card_without_middle_steps(self):
        got = check.check_card("a1", "t", card(body="\n## 结论\nx\n"))
        self.assertEqual(got[0]["state"], "缺中间步")

    def test_empty_middle_steps(self):
        got = check.check_card("a1", "t", card(body="\n## 中间步\n\n## 易混\nx\n"))
        self.assertEqual(got[0]["state"], "缺中间步")

    def test_bad_depth_and_score(self):
        self.assertEqual(check.check_card("a1", "t", card(depth="大概"))[0]["state"], "档位无效")
        self.assertEqual(check.check_card("a1", "t", card(score="十分"))[0]["state"], "分值无效")

    def test_low_score_short_card_passes(self):
        self.assertEqual(check.check_card("a1", "t", card(depth="辨认", score="3", body="x")), [])


class Audit(unittest.TestCase):
    def test_missing_orphan_and_out_of_scope(self):
        cards = {"a1": card(), "a9": card(), "a8": card()}
        actions = [action("a1"), action("a2"), action("a8", scope="了解"), action("a7", retired=True)]
        rows = {r["action"]: r["state"] for r in check.audit(cards, actions)}
        self.assertNotIn("a1", rows)
        self.assertEqual(rows["a2"], "缺卡")
        self.assertEqual(rows["a9"], "孤儿卡")
        self.assertEqual(rows["a8"], "范围外卡")
        self.assertNotIn("a7", rows)

    def test_clean(self):
        self.assertEqual(check.audit({"a1": card()}, [action("a1")]), [])


if __name__ == "__main__":
    unittest.main()
