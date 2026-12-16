# fork 说明

本仓库是 [Tihhapp/exam-prep](https://github.com/Tihhapp/exam-prep) `v0.4.0` 的 fork，版本号 `0.4.0+explain.1`（见 `VERSION`）。

## 相对上游 v0.4.0 的增量

| 位置 | 性质 | 内容 |
|---|---|---|
| `skills/explain-prep/` | 新增 | 讲解层：一考点一页讲解卡、三档深度、`scripts/check.py` 检查缺卡与深度不足，含三张示例卡 |
| `tests/test_check.py` | 新增 | 讲解层 11 项测试 |
| `README.md` | 修改 | 加「讲解层（可选）」一段 |
| `.gitattributes` | 修改 | vendor 路径 `src/exam_prep/vendor/` → `skills/exam-prep/scripts/vendor/`（上游重构后的失效路径） |

除以上外与上游 v0.4.0 逐字节相同；上游 `skills/exam-prep/` 未改一行。

## 讲解层怎么接

`skills/explain-prep/scripts/check.py` 通过 `prep.py --dir <课程目录> point list --json` 读取考点清单。讲解本身不产生证据：讲完必须发一道换条件的题，判读记「非独立」，不计通过。
