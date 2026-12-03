# PlanCheck 完整发布包

本仓库由两个同等重要的主要模块组成：TPS 自动检查与离线数据分析。两个模块均有独立中英文 README、运行步骤、输入输出说明及验证范围。

## 选择模块

| 主要模块 | 用途 | 入口 |
| --- | --- | --- |
| TPS 自动检查 | 在 RayStation 内读取参数、执行检查、记录人工判定并导出 CSV | [中文说明](scripts/raystation/README.zh-CN.md) / [English](scripts/raystation/README.md) |
| 离线数据分析 | 直接分析 raw data，生成运行时间、PAAD、图表及审核者研究结果 | [中文说明](scripts/analysis/README.zh-CN.md) / [English](scripts/analysis/README.md) |

## TPS 自动检查快速开始

1. 阅读[TPS 专用 README](scripts/raystation/README.zh-CN.md)，按[配置说明](docs/tps/configuration.md)核对本单位规则和环境，准备测试患者与 Case。
2. 在目标 RayStation 的兼容 IronPython/Windows .NET 脚本环境中加载 [self check test11.7.py](scripts/raystation/self%20check%20test11.7.py)。声明的实现基线为 RayStation 10B，实际目标版本/API 需验证。
3. 核对 Select Plan 和 Select BeamSet，点击 Check，阅读 Status/Prompt，完成相应 Pass/Fail 判定。
4. Check 自动写入一份 CSV；Print 通过导出对话框保存另一份人工确认 CSV。两者字段含义见[导出说明](docs/tps/export_format.md)。
5. 按[本地验证协议](docs/tps/local_validation.md)完成目标 TPS 验证。另提供[完整操作手册](docs/tps/user_guide.md)和[排错说明](docs/tps/troubleshooting.md)。

此模块依赖 TPS 提供的运行环境，不使用离线分析的 pip 环境。当前源代码不能直接作为普通 CPython 3 脚本运行。运行后导出的日志可含患者和操作者信息，目前没有匿名化导出模式。

## 离线数据分析快速开始

使用 CPython 3.12，在仓库根目录创建并激活虚拟环境。macOS/Linux 激活命令为 `source .venv/bin/activate`，Windows PowerShell 为 `.venv\Scripts\Activate.ps1`。

```bash
python -m venv .venv
python -m pip install -r requirements.txt
python run.py analyze-logs --input raw_data.csv --output output/log_analysis
python run.py checker --input examples/synthetic_checker_reviews.csv --output output/checker_analysis
```

安装依赖应在虚拟环境激活后执行。日志输入也支持单个 TPS CSV 或目录；输入只读，输出使用新的或空目录。详见[分析模块 README](scripts/analysis/README.zh-CN.md)、[数据格式](docs/data_formats.md)、[指标说明](docs/analysis.md)和[审核者分析](scripts/checker_study/README.zh-CN.md)。

## 示例与检查

- [TPS 导出示例](examples/tps_exports/README.md)：完全合成的自动记录与人工确认记录。
- [Raw data 示例](examples/synthetic_raw_data.csv)与[审核者示例](examples/synthetic_checker_reviews.csv)：完整离线演示输入。
- [验证记录](docs/validation.md)：区分离线辅助函数测试与目标 TPS 实际验证。

```bash
python run.py check-package
python tools/check_documentation.py
python -m unittest discover -s tests -v
python run.py demo --output output/demo
```

离线 TPS 辅助函数测试不加载 connect 或 Windows Forms。TPS 实际运行、参数适用性和临床规则仍需在目标环境验证。

## 完整目录

```text
scripts/raystation/      TPS 脚本及独立中英文 README
scripts/analysis/        日志分析及独立中英文 README
scripts/checker_study/   审核者研究子组件及中英文 README
docs/tps/               TPS 操作、配置、导出、本地验证、排错手册
examples/tps_exports/   合成 TPS 导出示例
config/                 单位规则核对表及 TPS 验证记录模板
tests/                  TPS 辅助函数、输入、统计与打包检查
tools/                  输入适配、文档检查及打包工具
```

真实数据和生成结果保存在受控外部位置或忽略的 data/、output/ 目录。包内不分发厂商 TPS/SDK。版权归属单位为上海市质子重离子医院研发中心，软件作者按提供顺序为邢影、杨舒然、盛尹祥子，覆盖 TPS 自动检查和数据分析两个主要模块，见[版权与作者信息](AUTHORS.zh-CN.md)。本项目采用 [BSD 3-Clause 许可证](LICENSE)。已记录[第三方依赖说明](THIRD_PARTY_NOTICES.md)与本地代码来源检查；维护仓库为 [mahoao/particle-plancheck](https://github.com/mahoao/particle-plancheck)，地址已写入元数据和引用文件；可选的版本 DOI 可在归档后补充。见[发布检查报告](docs/release_readiness.md)、[许可说明](LICENSING.md)及[源码检查记录](docs/tps_source_audit.md)。

## 生成压缩包

```bash
python tools/build_archive.py --output ../plancheck_complete_package.zip
```
