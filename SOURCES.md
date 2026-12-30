# 来源、生成方法与授权

本仓库是一道独立编写的合成图形编程题。代码和说明在 OpenAI Codex 辅助下写成。参考解、解析场景、独立试做分开编写。所有图像均由本仓库程序计算，无外部贴图、外部数据集、真实生产数据或购买素材。

| 内容 | 可追溯来源与复现入口 |
|---|---|
| 题面、未完成渲染器、公开测试和环境配置 | 仓库作者为本任务编写的 [题面](instruction.md)、[起始代码](environment/app/) 和 [构建定义](environment/Dockerfile) |
| 参考代码与 13 项测试 | [独立参考实现](solution/src/) 与 [推导](SOLUTION.md)，只调用标准库 |
| 数学真值 | [解析场景生成器](tests/analytic.py) 中显式给定坐标及有理数射线求交，详见 [样点坐标、真值与推导](evidence/probes.json) |
| 稠密帧与压力场景 | [压力场景](tests/extra.py) 与解析场景的合成图元、程序色板。由 [冻结工具](tools/freeze.py) 通过参考解计算，按样点独立复核 |
| 试做代码、答复与补丁 | 新上下文中的 OpenAI GPT-6 系列 Codex 试做，完整输入输出哈希在 [lineage.json](evidence/trial/lineage.json)，方法见 [试做记录](TRIAL.md) |
| 图像、分数和运行记录 | 由 [判分程序](tests/verify.py)、[颜色与深度诊断](tests/frames.py)、[重放器](tools/replay.py) 生成。图像内容只来自程序生成的几何和色值 |

[LICENSE](LICENSE) 覆盖本包原创材料中贡献者有权许可的部分，允许全球范围商业及非商业复制、再分发、转授权、改写、数据加工、模型训练、微调与评测，无需额外付费。该许可不主张第三方商标、外部运行时、平台服务或通用数学方法的权利。

## 增补复核材料

[独立几何复核](tools/check_geometry.py) 使用自编整数射线方程、矩形的半开区间和程序构造的深度层，不读取冻结帧或评分器。浮点边界判例根据题面规定的运算顺序推导。两个版本的独立检查结果位于各自的 geometry.json。离线验收页由 [report.py](tools/report.py) 以本包的 JSON 和 PNG 生成，无外部图标、字体、脚本或追踪服务。上述代码及数据适用同一份 LICENSE。

## 外部运行时与格式参考

仓库仅包含构建和执行指令，不附第三方二进制、库源码或容器层。评测期间不安装包。以下是运行环境与格式的核验入口。

- [Python 3.12 和标准库的 PSF 许可及附带声明](https://docs.python.org/3.12/license.html)。程序只依赖标准库。
- [Docker 官方 Python 镜像](https://hub.docker.com/_/python) 采用构建定义中固定的摘要。[镜像构建仓库的许可](https://github.com/docker-library/python/blob/master/LICENSE) 与 [Debian 组件许可](https://www.debian.org/legal/licenses/) 分开适用。镜像内各包声明可查 /usr/share/doc 下对应包的 copyright。
- [Harbor 任务规范](https://docs.harborframework.com/tasks/overview) 与 [配置格式](https://docs.harborframework.com/tasks/configuration) 用于对齐目录和元数据。[Harbor 0.32.0](https://pypi.org/project/harbor/0.32.0/) 仅用于可选格式解析，重放和判分无需安装 Harbor。
