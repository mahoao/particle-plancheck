# 审核者对照研究分析

此组件属于[离线数据分析模块](../analysis/README.zh-CN.md)，完成审核记录校验、描述统计、病例与审核者调整的时间比较和绘图，不访问 RayStation。

```bash
python run.py checker --input examples/synthetic_checker_reviews.csv --output output/checker_analysis
```

默认配置为 32 次审核、8 个病例、5 名审核者、23 个不同预设错误、每病例每方式两次审核，且审核者内方式数量平衡、无重复的审核者与病例组合。不同设计应使用 --config 指定经核对的配置，并评估模型适用性。

CSV 表头：

    case,site,checker,method,seconds,seeded,detected,missed,missed_item

seconds 明确使用秒；检出和漏检计数必须与 seeded 对应。XLSX 需有配置的工作表及以 病例、checker、审核方式 开头的明细表头。支持时间/时长单元格与 mm:ss/hh:mm:ss；纯数值单元格必须明确 --numeric-time-unit seconds 或 excel-days。

主模型为 seconds ~ tool + C(case) + C(checker)，使用 HC3 和 use_t=True；敏感性模型使用 log(seconds)。检出结果为描述性分析。输出包括标准化明细、分组统计、模型系数、环境记录、结果文字和图形；--report 可另生成 Word 报告，其版式需单独检查。

原输入文件只读。包内仅有合成示例。详细定义见[数据格式](../../docs/data_formats.md)及[分析指标](../../docs/analysis.md)。

## 版权与作者

版权归属单位：上海市质子重离子医院研发中心。软件作者按提供顺序为邢影、杨舒然、盛尹祥子；见[完整署名说明](../../AUTHORS.zh-CN.md)及[BSD 3-Clause 许可说明](../../LICENSING.md)。
