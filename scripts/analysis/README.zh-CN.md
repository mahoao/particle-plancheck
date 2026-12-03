# 离线数据分析

本模块与[TPS 自动检查](../raystation/README.zh-CN.md)同等属于仓库的主要功能。离线分析包括日志统计和[审核者对照研究分析](../checker_study/README.zh-CN.md)，直接接收用户提供的可分析 raw data。

## 安装

使用 CPython 3.12。在仓库根目录创建并激活虚拟环境，然后安装 requirements.txt。它与 RayStation 的 IronPython 环境独立，不依赖 connect 或 Windows Forms。

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

第二条应在虚拟环境激活后执行：macOS/Linux 使用 `source .venv/bin/activate`，Windows PowerShell 使用 `.venv\Scripts\Activate.ps1`。requirements-lock.txt 记录本地验证的具体版本。

## 日志分析

```bash
python run.py analyze-logs --input raw_data.csv --output output/log_analysis
```

也可以把 --input 指向单个 TPS CSV 日志或日志目录。原文件只读；单个长表 CSV 会在临时目录转换为分析读入格式，记录、值及状态保持原样。输出的 raw_input_mapping.json 对应原 log_id。

raw data 的表头为：

    log_id,export_time,execution_time_seconds,operator_id,item,value,auto_result,result,prompt

每行是一项评价，同一 log_id 的时间、运行时间和操作者等元数据需一致。示例见[合成 raw data](../../examples/synthetic_raw_data.csv)，详细格式见[数据格式文档](../../docs/data_formats.md)。使用 TPS 日志时，还需了解[自动记录和人工确认导出的 Result 区别](../../docs/tps/export_format.md)。

## 结果

统一入口执行 16 个分析程序，涵盖检查状态、实体计数、运行时间、模态/门控/射程移位器分组、PAAD、月/周趋势与敏感性分析及绘图。逐项成功或失败状态记录于 downstream_analysis_run_summary.csv。

指标定义见[分析说明](../../docs/analysis.md)，程序用途见[脚本清单](../../docs/script_inventory.md)。统计推断依赖实际观测量及适用分组；PAAD 反映记录到的提示频率，不等同于独立判定的临床错误率。

## 审核者研究

```bash
python run.py checker --input examples/synthetic_checker_reviews.csv --output output/checker_analysis
```

支持 CSV 和 XLSX，运行前应核对设计配置及时间单位。详见[审核者分析说明](../checker_study/README.zh-CN.md)。

## 演示与排错

```bash
python run.py demo --output output/demo
python -m unittest discover -s tests -v
python run.py check-package
```

使用新的或空输出目录。演示包含 12 条合成日志记录和 32 次合成审核，未接入真实 TPS。若报错，检查依赖环境、CSV 表头、同一 log_id 的元数据一致性、输出目录和 downstream_analysis_run_summary.csv。验证范围见[验证说明](../../docs/validation.md)。

实际数据生成的结果可含标识信息，应保存在受控位置或忽略的 output/ 目录。包内仅提供合成示例。

## 版权与作者

版权归属单位：上海市质子重离子医院研发中心。软件作者按提供顺序为邢影、杨舒然、盛尹祥子；见[完整署名说明](../../AUTHORS.zh-CN.md)及[BSD 3-Clause 许可说明](../../LICENSING.md)。
