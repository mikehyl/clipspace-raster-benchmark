# Clip-space Raster Benchmark · 1.1

**图形渲染引擎 · 专家级 Feature Implementation · 单题**

为已有的 CPU 软件渲染器实现一条确定性的纹理三角形绘制路径。难点在于齐次空间裁剪、亚像素共边归属、透视正确纹理坐标、屏幕线性深度和等深可见性必须同时成立。题面和源码使用英文，验收说明及试做记录使用中文。

[题面](instruction.md) · [起始代码](environment/app/) · [参考实现](solution/src/) · [算法说明](SOLUTION.md) · [评分与阻断](RUBRIC.md) · [试做](TRIAL.md) · [来源](SOURCES.md) · [授权](LICENSE)

| 参考色缓冲 | 参考深度，近处较亮 |
|---|---|
| ![Slanted textured triangles](evidence/reference/render.png) | ![Depth visualization](evidence/reference/depth.png) |
| **起始代码的差异热图** | **试做提交的差异热图** |
| ![Starter errors](evidence/starter/difference.png) | ![Trial errors](evidence/trial/difference.png) |

图中使用 96 × 60 的 stress-gallery 场景，按最近邻放大四倍。红色表示图元号错误，黄色表示深度错误，青色表示仅颜色错误，深蓝色表示吻合。多种错误重叠时按上述顺序显示。图像由软件渲染器和诊断程序产生。

## 验收入口

下载并解压后，直接打开 [REVIEW.html](REVIEW.html) 可离线切换渲染图、深度图和差异热图，按组或场景查看判分。网页使用包内的最近一次实测记录。需要自行复现时，在根目录执行下方命令。

```sh
python -B tools/accept.py
```

成功时末行以 PASS 开头，机器结果写入 `replay/acceptance.json`。要求总分、各项得分、逐场诊断、渲染图、深度图、差异热图及两个独立几何测试结果全部复现。起始代码特意保留缺陷，预期只能通过 1 个公开测试。若它也得满分，复核会失败。详见[四项要求与复核证据](ACCEPTANCE.md)。

1.1 保留原题、起始环境、参考解和首次独立试做的全部输入输出。增加 5 个浮点边界场景、3 个错误实现及独立几何测试。新增场景使用同一份原始答卷重新判分，没有让模型看到新增测试或再次作答。

## 分步复现

需要 Python 3.12 或更新版本及支持 Linux 容器的 Docker。首次构建须能取得 Dockerfile 中固定摘要的 Python 官方基础镜像，缓存后可离线重放。所有命令均从仓库根目录运行。

```sh
python -B tools/replay.py all
python -B tools/freeze.py
python -B tools/selfcheck.py
python -B tools/evidence.py
```

第一条按起始代码、参考解、试做顺序各用一个无网络容器，依次写入 `replay/` 下的独立目录。每次评分限制两个 CPU、1 GiB 内存、禁用网络、无宿主机目录挂载。后三条分别核对冻结帧、注入故障并交叉测试、检查交付证据。需要单独运行时使用 `python -B tools/replay.py reference` 或 `python -B tools/replay.py trial`。

| 版本与实跑记录 | 公开测试 | 自带回归 | 全帧场景 | 错误像素 / 9,577 | 未命中样点 / 187 | 诊断分 | Harbor reward |
|---|---:|---:|---:|---:|---:|---:|---:|
| [起始代码](evidence/starter/run.log) | 1/4 | 0 项 | 1/35 | 6,457 | 174 | 17/100 | 0 |
| [参考解](evidence/reference/run.log) | 4/4 | 13/13 | 35/35 | 0 | 0 | 100/100 | 1 |
| [GPT-6 试做](evidence/trial/run.log) | 4/4 | 12/12 | 35/35 | 0 | 0 | 100/100 | 1 |

本次评分环境为 Docker 29.8.2、Linux x86_64、CPython 3.12.16。另用 Windows AMD64、CPython 3.14.6 做[交叉核对](evidence/checks.log)。可选执行 `python -B tools/harbor_check.py` 检查 Harbor 任务结构，需另有 harbor==0.32.0。已用 Harbor 的 Task 解析器验证 schema 1.4 和 no-network 配置。实际运行记录来自直接调用 Docker 和题包入口脚本，未使用 Harbor CLI 调度代理。

## 作为一道题使用

1. 给被测模型 [instruction.md](instruction.md) 和仅由 [environment/](environment/) 构建的环境。工作目录为 /app。仓库整体包含答案和评分材料，勿把仓库根目录挂载给被测模型。
2. 模型可修改 raster.py、test_regressions.py。在 /app 执行 `python -B -m unittest -v test_public test_regressions`。起始实现只完成清屏和旧式平涂，公开测试中的功能断言应暴露其缺陷。
3. 作答结束后再把 [tests/](tests/) 放到 /tests，运行 `bash /tests/test.sh`。读取 /logs/verifier/reward.txt、grade.json、render.png、depth.png 和 difference.png。按 [Rubric](RUBRIC.md) 做最后的源码核查。
4. 仅在运行参考解时，先将 [solution/](solution/) 放到 /solution 并执行 `bash /solution/solve.sh`。评分器不导入参考源码。仓库中的原始记录与重放输出分离。

[完整样点](evidence/probes.json) 中每一项为像素横坐标、纵坐标、RGB、深度、图元号。JSON 的 null 表示背景的正无穷深度。仅做稠密帧比较的压力场景没有额外手算样点。若需审查误差，先看 grade.json 的 first_bad_xy 和各通道计数，再按场景名定位输入和真值。
