import unittest

from exam_prep.derive import FAIL, coverage, days_since, replay, scope, syndromes


def j(n, result="独立全对", role="主", form="应用", origin="q", condition="x"):
    return {
        "id": str(n),
        "order": n,
        "form": form,
        "role": role,
        "origin": origin,
        "condition": condition,
        "disposition": "有效",
        "result": result,
        "causes": ["概念遗忘"],
    }


class Decisions(unittest.TestCase):
    def test_sequences(self):
        for rows, state, gap in [
            ([], "未实测", False),
            ([j(1)], "已达标", False),
            ([j(1, form="回忆")], "形态不足", False),
            ([j(1, "猜对或有疑")], "待复测", False),
            ([j(1), j(1, FAIL)], "待复测", True),
            ([j(1, FAIL), j(1)], "待复测", True),
            (
                [j(1), j(2, FAIL, "辅"), j(3, role="辅"), j(4, role="辅")],
                "待复测",
                True,
            ),
            ([j(1, FAIL, "辅")], "未实测", True),
            ([j(1, FAIL), j(2, "受提示完成")], "待复测", True),
            ([j(1, FAIL), j(2)], "已达标", False),
            ([j(1), j(2, "受提示完成")], "已达标", False),
            ([j(1), dict(j(2), disposition="待复核")], "已达标", False),
        ]:
            with self.subTest(rows=rows):
                got = replay("应用", rows)
                self.assertEqual((got["state"], got["gap"]), (state, gap))

    def test_recognition(self):
        def r(n, q, c):
            return j(n, form="辨认", origin=q, condition=c)

        a, b, c = r(1, "a", "x"), r(2, "a", "y"), r(3, "b", "x")
        for rows in ([a, b], [a, c], [a, r(1, "b", "y")], [a, r(2, "b", None)]):
            self.assertEqual(replay("辨认", rows)["state"], "待复测")
        self.assertEqual(replay("辨认", [a, b, c])["state"], "已达标")
        self.assertTrue(replay("辨认", [a, b, c, j(4, FAIL)])["gap"])

    def test_scope(self):
        a = {"id": "a1", "chapter": "C", "topic": "T", "source": "m"}
        k = {"target": "C", "rule": "明确排除", "basis": "当期明示", "id": "k"}
        d = {"target": "a1", "mode": "加练"}
        for claims, orders, expected in [
            ([], [], "主练"),
            ([k], [], "明确排除"),
            ([k], [d], "额外练习"),
            ([dict(k, rule="了解")], [d], "主练"),
            ([dict(k, scene="旧卷")], [], "主练"),
            ([k, dict(k, id="b", rule="主练")], [], "主练"),
            ([], [dict(d, mode="阅读")], "主练"),
            ([], [dict(d, mode="移出")], "学习者移出"),
        ]:
            self.assertEqual(scope(a, claims, orders, None)["scope"], expected)
        self.assertEqual(scope(dict(a, source=None), [], [], None)["scope"], "待核候选")
        self.assertEqual(coverage([])["total"], 0)

    def test_stamp_and_failure_reason(self):
        from datetime import datetime

        rows = [dict(j(1), at="2026-12-10T09:00:00")]
        now = datetime(2026, 12, 14, 9, 0)
        self.assertEqual(replay("应用", rows, now)["days"], 4)
        self.assertIsNone(replay("应用", rows)["days"])
        self.assertIsNone(days_since("坏时间", now))
        self.assertEqual(replay("应用", [dict(j(1), causes=None)])["causes"], [])
        # 同一尝试里先错后对：状态是待复测，原因不能写成矛盾的成功
        mixed = [dict(j(1), result=FAIL, causes=["概念遗忘"]), j(1)]
        self.assertEqual(replay("应用", mixed)["reason"], FAIL)

    def test_syndromes(self):
        rows = [
            dict(j(1), scope="主练", causes=["概念遗忘"]),
            dict(j(2), scope="主练", causes=["概念遗忘", "原理误区"]),
            dict(j(3), scope="主练", causes=["概念遗忘"]),
            dict(j(4), scope="了解", causes=["概念遗忘"]),
        ]
        got = syndromes(rows)
        self.assertEqual([s["cause"] for s in got], ["概念遗忘"])
        self.assertEqual((got[0]["count"], len(got[0]["actions"])), (3, 3))
        self.assertTrue(got[0]["advice"])
        self.assertEqual(syndromes(rows, 4), [])
