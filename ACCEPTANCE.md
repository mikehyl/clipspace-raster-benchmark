# 验收步骤与证据 · 1.1.0

本题用于评测代码模型能否在既有 Python 软件渲染器中实现一个完整功能。被测模型需要同时正确处理近平面裁剪、亚像素边界、透视纹理插值与深度遮挡。题面、公开用例和起始代码均与首次试做一致。下面列出四个验收项目、复核步骤和判定方法。

## 先复现，再审查

下载完整包后解压，在任务根目录使用 Python 3.12 或更新版本和 Linux Docker 引擎。Docker 须能分配 2 CPU、1 GiB 内存并取得 [Dockerfile](environment/Dockerfile) 中固定摘要的官方镜像。首次取得基础镜像可能需要网络。实际评分容器禁用网络，无宿主目录挂载。评测重放无需模型账号、令牌、外部纹理或付费接口。

    python -B tools/accept.py

等待脚本正常退出，确认末行以 PASS 开头且本地生成的 `replay/acceptance.json` 显示 `status = PASS`。仓库中另存了[本次实测汇总](evidence/acceptance.json)和[复核日志](evidence/checks.log)。若只查看记录，可直接用浏览器打开 [REVIEW.html](REVIEW.html)。该页由包内日志与图片生成，不联网，不执行参评代码。

| 要求 | 查验位置及方法 | 本版实测 |
|---|---|---|
| 1. 单题、环境、参考解、评分与阻断 | 读[题面](instruction.md)，查看 [Harbor 元数据](task.toml)、[起始应用](environment/app/)、[解法](SOLUTION.md)及[评分入口](tests/test.sh)。运行上方命令对照缺陷基线和参考解。 | 基线 17 分，reward 0。参考解 100 分，reward 1。Harbor 0.32.0 解析 schema 1.4，实跑为 Docker 直接调用脚本。 |
| 2. 可执行 Rubric | 对读 [RUBRIC.md](RUBRIC.md)、[静态检查](tests/audit.py)、[测试敏感度](tests/sensitivity.py)和[评分器](tests/verify.py)。执行 `python -B tools/selfcheck.py` 查看故障实现。 | 功能 70 分，回归测试 12 分，代码质量 8 分，改动范围 5 分，规范 5 分。正常对照通过，14 个故障实现均返回 reward 0。 |
| 3. 强模型真实试做与判分 | [试做过程](TRIAL.md)含输入边界及已知限制。核对[原始答复](evidence/trial/model_response.txt)、[答卷](evidence/trial/candidate/)、[补丁](evidence/trial/answer.patch)、[完整日志](evidence/trial/run.log)和[分项判分](evidence/trial/grade.json)。 | 同一份 GPT-6 系列 Codex 原始答卷复测得 100 分，公开测试 4/4，回归 12/12。未改写答卷，未再次向模型出题。 |
| 4. 来源、训练、评测及改编授权 | 按 [SOURCES.md](SOURCES.md) 追溯素材、生成器、外部运行时及 [LICENSE](LICENSE) 适用范围。 | 程序生成场景、纹理及图像。可复核训练、评测、改写、分发和转授权条款，未打包第三方镜像。 |

## 准确性与误差定位

在 35 个评分场景中，参考解和试做分别通过全部 9,577 个基准像素及 187 个独立推导的样点。每一帧还逆转绘制顺序并变换纹理和 ID。若出现差异，先看各次运行目录的 grade.json 中的 `first_bad_xy` 和通道统计，再查 [probes.json](evidence/probes.json) 中的期望值或相应金帧。验收页的图像只展示 stress-gallery 场景，数值汇总覆盖完整套件。

1.1 新增五个场景，覆盖二进制浮点相邻深度、裁剪端点顺序造成的覆盖及纹理差异、用乘倒数代替除法产生的两种纹理边界偏移。[自测日志](evidence/checks.log)中对应的错误实现分别得到 98、96、96 分。三者均未过关。题面、首次试做和原有 30 个场景保持不变。

## 独立几何复查

在根目录可单独运行以下两条命令。脚本不读取参考帧和评分器，每轮只导入待检查的那一份渲染实现，固定种子 22810。此项复查不重复计入百分制。对不受信任的第三方源码，请使用独立隔离的评测机。

    python -B tools/check_geometry.py solution/src/raster.py
    python -B tools/check_geometry.py evidence/trial/candidate/raster.py

| 独立测试 | 计入的位置 | 核查方式 |
|---|---:|---|
| 1,200 帧整数射线求交 | 101,544 | 求解像素射线与未裁剪三角形的齐次方程，检查近、远、w 平面、颜色、深度与归属。另有 8 个奇异或恰在边界的位置未计入。 |
| 600 个矩形 | 276,376 | 两半分开绘制，依半开区间判断每个位置应被覆盖零次或一次，避免深度测试遮住重画。 |
| 200 帧极值与遮挡 | 800 | 每帧 128 个面，打乱顺序，检查相邻浮点深度、等深 ID、最大尺寸纹理及极端 UV。 |

每份实现均检查 378,720 个位置。Linux CPython 3.12.16 的[参考解记录](evidence/reference/geometry.json)和[试做记录](evidence/trial/geometry.json)与 Windows CPython 3.14.6 的[参考解记录](evidence/reference/geometry-host.json)和[试做记录](evidence/trial/geometry-host.json)一致。统计单位为测试中的采样位置，同一套用例在不同版本和系统间不累加。

请按 [Rubric](RUBRIC.md) 的人工复核条款最后核对两个提交文件。参考解与试做均按三角形包围盒遍历像素，未发现读取隐藏答案、预置帧或按特定场景返回固定结果。自动测试只覆盖给定输入，不替代源码审查。
