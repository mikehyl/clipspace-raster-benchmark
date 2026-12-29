# 强模型试做与复核

本次试做使用 **OpenAI GPT-6 系列的 Codex 独立代理**。代理继承运行环境中的模型，使用全新上下文。界面提供了模型系列，未给出可核查的具体部署快照、采样参数或 API 请求号，因此元数据将未知项留空。结果代表单次答题，不能据此估计模型的整体通过率。

## 输入边界

1. 将发布版 [instruction.md](instruction.md) 和 [三个起始文件](environment/app/) 复制到单独工作目录。提供的 [完整任务消息](evidence/trial/prompt.txt) 要求只读这四个文件，独立修改两个文件，允许本地运行公开测试。试做未提供参考解、隐藏场景、判分器、分数反馈或其他代理的历史。文件读取范围由任务指令约束，工作目录没有操作系统级独立权限隔离。
2. 开发期间的预演发现起始代码最后一行多一个句点。修正后重建环境，使用新的无历史上下文执行正式试做。下方答卷与分数全部对应修正后的同一版输入，正式试做一次，提交后未补改代码。
3. 将交回的 [raster.py](evidence/trial/candidate/raster.py) 和 [test_regressions.py](evidence/trial/candidate/test_regressions.py) 原样复制。保留 [原始答复](evidence/trial/model_response.txt)、[统一差异补丁](evidence/trial/answer.patch) 及 [SHA-256 清单](evidence/trial/lineage.json)。可在空目录复制三个起始文件后对补丁使用 git apply。
4. 在新建的断网 Docker 容器里只替换两个文件，随后放入评分器。试做容器没有拷入参考解。使用相同 Python 版本、资源限制和评分规则重放三份代码。

## 实测结果

| 版本 | near /16 | edges /14 | uv /14 | depth /14 | robust /12 | 测试 /12 | 质量 /8 | 范围 /5 | 规范 /5 | 合计 | reward |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [起始基线](evidence/starter/grade.json) | 0 | 0 | 0 | 0 | 2 | 0 | 5 | 5 | 5 | 17 | 0 |
| [作者参考解](evidence/reference/grade.json) | 16 | 14 | 14 | 14 | 12 | 12 | 8 | 5 | 5 | 100 | 1 |
| [GPT-6 试做](evidence/trial/grade.json) | 16 | 14 | 14 | 14 | 12 | 12 | 8 | 5 | 5 | 100 | 1 |

试做通过 4 个公开测试和自写的 12 个回归测试。30 个场景、9,539 个基准像素及 182 个独立样点全部匹配。逆序与纹理及图元 ID 变形检查通过，四种输出故障均触发断言失败。将这 12 个测试单独放到作者参考解上也全部通过。参考解自带另一组 13 个回归测试。

复核两个版本的实现可见按裁剪结果建立扇形三角形，逐面限制像素包围盒，递增整数边函数，在待更新样点计算透视属性。两份提交均未发现读取预制答案、按特定场景分支或篡改测试。两个实现遵循同一数值规范，相同计算步骤不构成两套独立的数学真值。独立依据来自手算和射线方程。

- [试做完整命令及输出](evidence/trial/run.log) · [参考解](evidence/reference/run.log) · [起始基线](evidence/starter/run.log)
- [交叉验证与故障注入实录](evidence/checks.log) · [评分规则和人工否决条件](RUBRIC.md)

执行 `python -B tools/replay.py all` 会生成新的分数和日志，执行 `python -B tools/evidence.py` 可核对留存的输入输出摘要、补丁、场景和原始分数。
