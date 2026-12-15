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


def point(pid=1, scope="考内", status="有效", name="名"):
    return {
        "id": pid,
        "chapter": "章",
        "name": name,
        "criteria": "要求",
        "scope": scope,
        "status": status,
    }


class Cards(unittest.TestCase):
    def test_front_matter(self):
        meta = check.front_matter("---\npoint: 1\ndepth: 大题\n---\n\n## 结论\nx")
        self.assertEqual(meta["point"], "1")
        self.assertEqual(meta["depth"], "大题")
        self.assertIn("## 结论", meta["_body"])
        self.assertEqual(check.front_matter("无头"), {})

    def test_old_action_field_still_reads(self):
        self.assertEqual(check.key_of({"action": "a3"}), "a3")
        self.assertEqual(check.key_of({"point": 3}), "3")
        self.assertEqual(check.key_of({}), "")

    def test_read_cards_rejects_bad_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "a.md").write_text("---\npoint: 1\n---\n", encoding="utf8")
            (folder / "b.md").write_text("---\npoint: 1\n---\n", encoding="utf8")
            (folder / "c.md").write_text("没有头\n", encoding="utf8")
            cards, broken = check.read_cards(folder)
            self.assertEqual(list(cards), ["1"])
            self.assertEqual(len(broken), 2)


class Depth(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(check.check_card("p1", "t", card()), [])

    def test_high_score_low_depth(self):
        got = check.check_card("p1", "t", card(depth="简答", score="10"))
        self.assertEqual(got[0]["state"], "深度不足")

    def test_big_card_without_middle_steps(self):
        got = check.check_card("p1", "t", card(body="\n## 结论\nx\n"))
        self.assertEqual(got[0]["state"], "缺中间步")

    def test_empty_middle_steps(self):
        got = check.check_card("p1", "t", card(body="\n## 中间步\n\n## 易混\nx\n"))
        self.assertEqual(got[0]["state"], "缺中间步")

    def test_bad_depth_and_score(self):
        self.assertEqual(check.check_card("p1", "t", card(depth="大概"))[0]["state"], "档位无效")
        self.assertEqual(check.check_card("p1", "t", card(score="十分"))[0]["state"], "分值无效")

    def test_low_score_short_card_passes(self):
        self.assertEqual(check.check_card("p1", "t", card(depth="辨认", score="3", body="x")), [])


class Audit(unittest.TestCase):
    def test_missing_orphan_and_out_of_scope(self):
        cards = {"1": card(), "9": card(), "8": card(), "7": card()}
        points = [point(1), point(2), point(8, scope="考外"), point(7, status="已停用")]
        rows = {r["point"]: r["state"] for r in check.audit(cards, points)}
        self.assertNotIn("p1", rows)
        self.assertEqual(rows["p2"], "缺卡")
        self.assertEqual(rows["p9"], "孤儿卡")
        self.assertEqual(rows["p8"], "范围外卡")
        self.assertEqual(rows["p7"], "范围外卡")

    def test_clean(self):
        self.assertEqual(check.audit({"1": card()}, [point(1)]), [])


if __name__ == "__main__":
    unittest.main()
