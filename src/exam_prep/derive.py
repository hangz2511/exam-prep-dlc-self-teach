"""Pure decisions over ordered course facts."""

from datetime import datetime
from itertools import combinations, groupby

FORMS = "辨认 回忆 应用"
FAIL = "错或部分错"

ADVICE = {
    "概念遗忘": "合上资料短问一次，先写再对，不复述整章",
    "原理误区": "换边界条件重问，答完补一句因果",
    "方法盲区": "独立完成一次关键操作，只看首处偏差",
    "计算与审题失误": "换单位 → 代公式 → 算到底 → 带单位写答",
    "归因待查": "回看原答，先定位错在哪一步再归类",
}


def scope(a, claims, directives, scene):
    def matches(record):
        if "where" in record and record["where"] is None:
            return False
        if "where" in record:
            return all(a[k] == v for k, v in record["where"].items())
        return record["target"] in {"course", a["chapter"], a["topic"], a["id"]}

    ambiguous = [
        r["id"]
        for r in claims + directives
        if "where" in r
        and r["where"] is None
        and r["target"] in (a["chapter"], a["topic"])
        and not r.get("revoked")
    ]
    applicable = [c for c in claims if matches(c) and c.get("scene", scene) == scene]
    replaced = {c.get("replaces") for c in applicable}
    active = [c for c in applicable if c["id"] not in replaced]
    explicit = [c for c in active if c["basis"] == "当期明示" and c["rule"] != "未知"]
    rules = {
        c["rule"]
        for c in explicit or active
        if c["rule"] in ("主练", "了解", "明确排除")
    }
    group = next(iter(rules)) if len(rules) == 1 else "主练"
    if not a.get("source") or a.get("candidate"):
        group = "待核候选"
    paused = False
    base = group
    for d in directives:
        if not matches(d) or d.get("revoked"):
            continue
        mode = d["mode"]
        if mode in ("暂停", "阅读", "恢复"):
            paused = mode != "恢复"
        elif mode == "移出":
            group = "学习者移出"
        elif mode == "加练":
            group = "主练" if base in ("了解", "主练") else "额外练习"
    return {
        "scope": "退场" if a.get("retired") else group,
        "paused": paused,
        "conflict": len(rules) > 1 or bool(ambiguous),
        "ambiguous": ambiguous,
        "basis": [c["id"] for c in active],
    }


def days_since(stamp, now=None):
    """Whole days between an ISO stamp and now. Unknown stamps stay unknown."""
    if not stamp or now is None:
        return None
    try:
        then = datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return None
    if then.tzinfo and not now.tzinfo:
        now = now.replace(tzinfo=then.tzinfo)
    return max((now - then).days, 0)


def replay(target, rows, now=None):
    tested = matched = gap = passed = False
    wins = []
    review = []
    causes = set()
    reason = "未安排"
    last = None
    for attempt, batch in groupby(rows, lambda j: j["order"]):
        errors, successes = [], []
        for j in batch:
            if j["disposition"] == "待复核":
                review.append(j["id"])
            if j["disposition"] != "有效":
                if reason == "未安排":
                    reason = j["disposition"]
                continue
            reason = j["result"]
            if j.get("at"):
                last = j["at"]
            if j["result"] == FAIL:
                errors.append(j)
            if j["role"] != "主":
                continue
            tested = True
            if j["form"] == target:
                matched = True
                if reason == "独立全对":
                    successes.append(
                        (
                            attempt,
                            j["origin"],
                            j.get("condition"),
                            j.get("fingerprint", j["origin"]),
                        )
                    )
        if errors:
            wins.clear()
            passed = False
            gap = True
            reason = FAIL
            for j in errors:
                causes.update(j.get("causes") or [])
            continue
        wins.extend(successes)
        if target == "辨认":
            passed = any(
                x[2] and y[2] and all(a != b for a, b in zip(x, y))
                for x, y in combinations(wins, 2)
            )
        else:
            passed = bool(wins)
        if passed:
            gap = False
            causes.clear()
    state = (
        "未实测"
        if not tested
        else "形态不足"
        if not matched
        else "已达标"
        if passed
        else "待复测"
    )
    return {
        "state": state,
        "tested": tested,
        "matched": matched,
        "gap": gap,
        "causes": sorted(causes),
        "review": review,
        "reason": "辨认待二检" if wins and not passed else reason,
        "last": last,
        "days": days_since(last, now),
    }


def syndromes(rows, threshold=3):
    """Causes that repeat across actions, so one fix can clear several gaps."""
    count, hit = {}, {}
    for a in rows:
        if a["scope"] not in ("主练", "额外练习"):
            continue
        for cause in a.get("causes") or []:
            count[cause] = count.get(cause, 0) + 1
            hit.setdefault(cause, []).append(a["id"])
    return [
        {
            "cause": cause,
            "count": n,
            "actions": hit[cause],
            "advice": ADVICE.get(cause, ""),
        }
        for cause, n in sorted(count.items(), key=lambda kv: (-kv[1], kv[0]))
        if n >= threshold
    ]


def coverage(rows):
    main = [a for a in rows if a["scope"] == "主练"]
    topics = {}
    for a in main:
        counts = topics.setdefault(a["chapter"] + " / " + a["topic"], [0, 0])
        counts[0] += int(a["state"] == "已达标")
        counts[1] += 1
    return {
        "total": len(main),
        "tested": sum(a["tested"] for a in main),
        "matched": sum(a["matched"] for a in main),
        "passed": sum(a["state"] == "已达标" for a in main),
        "topics": topics,
    }
