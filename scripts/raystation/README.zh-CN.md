# TPS 自动检查工具

TPS 自动检查与[离线数据分析](../analysis/README.zh-CN.md)是本仓库的两个主要模块。此模块在 RayStation 内读取和展示患者、计划、BeamSet 与束流参数，执行规则检查，并记录人工确认结果。

## 脚本与运行环境

- [self check test11.7.py](self%20check%20test11.7.py)：用于目标 TPS 部署和验证的主要候选脚本。
- [self check test11.6.py](self%20check%20test11.6.py)：另一个源码版本，供比较和核对。

声明的实现环境为 RayStation 10B、IronPython 和 Windows .NET。脚本依赖 clr、System.Windows.Forms、System.Drawing 和 TPS 自带的 connect 模块，包含 IronPython 2 风格语法及 .NET 枚举写法，不能当作普通 CPython 3 脚本直接运行。根目录 requirements.txt 用于离线分析，不是此 GUI 的安装依赖；仓库不分发 TPS 或厂商 SDK。

## 首次部署

1. 将 11.7 脚本复制到本机 TPS 允许使用的脚本位置，保留一个可追溯的工作副本。
2. 按[参数与规则配置说明](../../docs/tps/configuration.md)核对单位名称约定、机器假设、成像系统匹配、阈值和导出位置。
3. 检查 _default_base_dir。默认路径是当前 Windows 用户的 Documents/PlanCheckReports。
4. 在目标 TPS 中准备测试患者、Case、计划与 BeamSet，确认相关数据对象及脚本权限可用。
5. 使用本机 RayStation 对应版本的脚本界面加载并运行 self check test11.7.py。不同安装版本的菜单和脚本管理方式以本机手册为准。

配置目录中的 JSON 是核对记录表，不会自动修改 GUI 参数。参数仍在脚本中定义。厂商的[脚本功能说明](https://www.raysearchlabs.com/media/publications/white-papers/scripting-in-raystation/)可作为运行环境与 State Viewer 的参考。

## 日常操作

1. 在 TPS 内打开测试患者和 Case，尽可能同时打开目标计划和 BeamSet。
2. 启动脚本后，核对 Select Plan 和 Select BeamSet。脚本优先匹配当前对象；未匹配时可能默认第一项，因此必须确认实际选择。
3. 按需要启用 Enable ROI Simplification Check，默认不启用。此选项检查轮廓点数并提示人工处理，所核对代码没有调用自动简化轮廓的操作；启用后可能增加耗时。
4. 点击 Check，等待 Processing 结束。结果区按 Basic Information、Plan Information、BeamSet Information 展示，包含束流级参数。
5. 阅读 Item、Content、Status 和 Prompt，完成需要人工处理的 Pass/Fail 判定。Basic Information 的 Pass all in this section 只是批量勾选，不代替实际核对。
6. 每一对判定框都有选择后，Print 才可用。存在 Fail 时也可能启用 Print；按钮是否可用不能作为计划是否合格的依据。
7. 点击 Print，填写可选的 Operator ID、选择 Save path，并 Confirm 导出 CSV。这里的 Print 实际是 CSV 导出，不是打印机或 PDF 功能。
8. TPS 中相关参数发生变化后，重新执行 Check 更新结果和自动记录。

更详细的行为说明见[操作手册](../../docs/tps/user_guide.md)。

## 三种判定方式

| 方式 | 自动显示 | 人工操作 |
| --- | --- | --- |
| 人工检查 | 黄色审阅提示，不能直接当作已确认错误 | 选择 Pass 或 Fail |
| 全自动检查 | 按规则给出 PASS 或 FAIL，判定框锁定 | 按本地流程处理问题后重新检查 |
| 半自动检查 | 满足规则时 PASS，否则 WARN | 对 WARN 结合背景信息选择 Pass 或 Fail |

部分参考信息行按展示用途自动标为通过。PASS 只表示符合已实现规则，并不构成整个计划的临床批准。

## 自动记录与人工确认导出

Check 生成结果后会自动写入 Documents/PlanCheckReports/auto，自动记录的 AutoResult 与 Result 相同。随后点击 Print 导出的是另一份人工确认记录，其中 AutoResult 保留自动图标状态，Result 记录最终 Pass/Fail。

ExecutionTimeSeconds 是 Check 的处理耗时，不是整个人工审核耗时。自动记录汇总行的 Failed 是全部非 PASS 行数，包含 WARN；分析具体状态时应读取明细。两个输出的用途和字段见[导出格式说明](../../docs/tps/export_format.md)，并提供了[完全合成的导出示例](../../examples/tps_exports/README.md)。

运行后日志及文件名可含患者和操作者信息，目前没有匿名化导出模式。版权归属单位为上海市质子重离子医院研发中心；软件作者按提供顺序为邢影、杨舒然、盛尹祥子，见[版权与作者信息](../../AUTHORS.zh-CN.md)。本项目采用 [BSD 3-Clause 许可证](../../LICENSE)，相关说明见[源码检查记录](../../docs/tps_source_audit.md)和[许可说明](../../LICENSING.md)。

## 本地验证与维护

按[本地验证步骤](../../docs/tps/local_validation.md)测试对象选择、三种判定模式、阈值边界、导出和异常情况，并填写 config/tps_local_validation.example.json。离线测试不能替代目标 TPS 内的验证。常见问题见[排错说明](../../docs/tps/troubleshooting.md)。
