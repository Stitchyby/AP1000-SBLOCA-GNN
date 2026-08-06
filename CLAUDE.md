# TRANSFORM / AP1000 项目说明

## Part 1 — Claude Code 常用命令速查

忘了怎么操作就看这一节。

### 会话与历史
| 命令 | 作用 |
|---|---|
| `/resume` | 列出本项目历史会话，选一个继续（上下文完整恢复） |
| `claude --continue` | 命令行直接续最近一次会话 |
| `/clear` | 清空上下文。**换话题时用**（如从调 Modelica 切到写 GNN 脚本） |
| `/compact` | 手动压缩上下文，可加指示：`/compact 保留 CMT 阀门建模细节` |
| `/context` | 查看当前上下文占用多少 |
| `Esc` `Esc` | 连按两次，回退到对话中较早的节点 |
| `/rewind` | 回退对话**并把文件一起回滚**（改崩模型时救命） |

上下文快满会自动压缩，不用主动新开会话。

如果出现：

“无法加载文件 C:\Program Files\nodejs\npm.ps1，因为在此系统上禁止运行脚本”

在同一个端口界面运行命令：

Set-ExecutionPolicy Bypass -Scope Process

### 模型
| 命令 | 作用 |
|---|---|
| `/model` | 切换模型。建模、GNN 架构设计用 Opus；批量改名、跑脚本用 Sonnet 省额度 |
| `/fast` | 快速模式，仍是 Opus，输出更快 |

### 给我文件
- 直接说路径或文件名，我自己去读：「看下 AP1000_SBLOCA_LetfAndRight_PumpCorrect.mo 里 CMT 部分」
- `@` 触发路径补全：`@AP1000_test/compare_dymola_mat.py`
- 图片 **Ctrl+V** 直接粘贴（Dymola 报错截图、仿真曲线都能看）
- `/add-dir D:\各种文件夹\AP1000建模相关文件夹` 把外部目录加进来，之后不用给全路径

### 其它常用
| 命令 | 作用 |
|---|---|
| `/code-review` | 审当前改动。**GNN 代码务必用**：数据泄漏、标签错位这类 bug 不报错但结果全假 |
| `/init` | 生成/更新本文件 |
| `! <命令>` | 自己跑一条命令，输出直接进对话（如 `! git status`） |
| 「记住…」 | 直接说「记住我用 Esdirk45a 求解器」，我会写进长期记忆 |
| `Shift+Tab` | 切换权限模式（每次确认 / 自动接受编辑 / 计划模式） |
| `Ctrl+C` | 打断我当前的动作 |

## Part 2 — 项目结构

TRANSFORM Modelica 库的 fork（约 3410 个 `.mo`）。**上游库文件不要改**：`Fluid/` `Nuclear/` `HeatExchangers/` `Media/` `Controls/` `Blocks/` `Math/` `Icons/` 等。

### 我自己的代码在这两处

**`AP1000_test/`** — 活跃工作区，当前主力。
- `AP1000_SBLOCA_LetfAndRight_PumpCorrect.mo`（约 30 万字符）— **当前主模型**
- `AP1000_SBLOCA_LetfAndRight.mo`、`AP1000_SBLOCA_Own.mo`、`AP1000_SmallBreak_LOCA_pre_correct.mo` — 早期版本
- `AP1000_CMT/`、`AP1000_SmallBreak_LOCA_clean/`、`HF_RBF/`、`HF_validation/` — 子专题
- `*.mos` — Dymola 仿真脚本；`*.log` — 仿真日志；`*.mat` — 结果
- `compare_dymola_mat.py`、`AP1000_SmallBreak_LOCA_clean/analyze_*.py` — 结果分析脚本
- `AP1000_RCP_Modeling_Description_CN.md`、`HANDOFF_AP1000_SteadyState_Calibration_CN.md` — 建模记录

**`AP1000/`** — 早期结构化尝试，**目前不可加载**：缺 `package.mo`（只有 `package.bak-mo`），且未列入根 `package.order`。要用得先恢复这两处。

### 注意
- 根 `package.order` 里有 `AP1000_test`，没有 `AP1000`
- `.bak-mo` 是手工备份，纳入 git 后可逐步淘汰
- 仿真结果 `.mat` 共约 6.7 GB（最大单个 858 MB），**绝不进 git**

## Part 3 — Dymola 工作流

Dymola 2023x，装在 `D:\software\Dymola\`，可执行文件 `D:\software\Dymola\bin64\Dymola.exe`。

### 用 .mos 脚本跑仿真
沿用 `AP1000_test/simulate_rcp_integrated_calibration.mos` 的模板：

```modelica
cd("D:/TRANSFORM_Codex/TRANSFORM");
openModel("D:/TRANSFORM_Codex/TRANSFORM/package.mo");

logFile = "D:/TRANSFORM_Codex/TRANSFORM/AP1000_test/<名称>.log";
if Modelica.Utilities.Files.exist(logFile) then
  Modelica.Utilities.Files.removeFile(logFile);
end if;

ok = simulateModel(
  "TRANSFORM.AP1000_test.<模型全名>",
  stopTime=600, numberOfIntervals=12000,
  tolerance=1e-4, method="Esdirk45a",
  resultFile="D:/TRANSFORM_Codex/TRANSFORM/AP1000_test/<结果名>");

Modelica.Utilities.Streams.print("success=" + String(ok) + "\n" + getLastError(), logFile);
// exit();   // 批处理时取消注释
```

约定：路径用正斜杠且写绝对路径；`resultFile` 不带 `.mat` 后缀；求解器 `Esdirk45a`、`tolerance=1e-4` 是本模型的惯用配置；结尾 `exit()` 注释掉是为了留在 Dymola 里画图，**无人值守批量跑时必须启用**。

无头运行：
```bash
"D:/software/Dymola/bin64/Dymola.exe" /nowindow "路径/脚本.mos"
```

### 编译产物
根目录的 `dsmodel.c` `dsin.txt` `dsfinal.txt` `dslog.txt` `dymosim.exe` `*.obj` `buildlog.txt` 都是 Dymola 生成的，不进 git。

## Part 4 — Python 环境

**一律用 `./.venv/Scripts/python.exe`**（3.12.13）。系统 `python` 是 WindowsApps 占位符，不可用。

已装：numpy 2.5.1、scipy 1.18.0、matplotlib 3.11.1、iapws 1.5.5、pytest 9.1.1

读 Dymola `.mat` 用 `scipy.io.loadmat`，参考 `AP1000_test/compare_dymola_mat.py`。**大文件注意**：单个 `.mat` 可达 858 MB，按需提取变量，不要整个读进内存。

GNN 阶段需要 torch + torch-geometric，尚未安装。

## Part 5 — 研究背景

课题：压水堆非能动安全系统故障链路诊断。路线文档 `D:\各种文件夹\AP1000建模相关文件夹\个人研究路径-主.docx`。

主工况：**SBLOCA + CMT 注入路径功能退化**，四类子工况——单个并联 AOV 开度不足/拒开、两阀正常但公共注入线/DVI 阻力增大、CMT 液位传感器偏差致 ADS 触发异常、双阀共因失效。

五阶段：模型完善与 SBLOCA 基准验证 → 参数化故障注入 → 数据集与四层标签（类别/部件/严重度/传播路径）→ 从 `connect` 提取物理-测量-控制拓扑建异构故障图 → GNN 诊断与可解释性评价。

写代码时注意两点：`connect` 语句保持可解析（拓扑提取要用）；真实值与测量值分离命名（`level_true` / `level_measured`），这是可解释诊断的基础。
