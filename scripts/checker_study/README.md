# Controlled checker-study analysis

This is a component of the primary [Data Analysis module](../analysis/README.md). analyze_checker.py validates supplied review records and computes descriptive time/detection statistics, case/checker-adjusted time comparisons and figures. It does not access RayStation.

## Run from the repository root

```bash
python run.py checker --input examples/synthetic_checker_reviews.csv --output output/checker_analysis
```

For another design, supply --config with a reviewed configuration. The included study_config.json describes 32 reviews, 8 cases, 5 checkers, 23 distinct seeded errors, two reviews per case/method, balanced methods within checker and no repeated checker-case pair.

## Inputs and time units

The canonical CSV header is:

    case,site,checker,method,seconds,seeded,detected,missed,missed_item

Use C01-style cases, Checker01-style checkers and Manual/Tool-assisted methods. seconds is explicit numeric seconds. Positive times and reconciled integer counts are required. Missed-item labels must agree with whether missed is zero.

For XLSX, the sheet name comes from the configuration and the detail header begins 病例, checker, 审核方式. Time/duration cells and mm:ss/hh:mm:ss strings are supported. For plain numeric Excel cells use --numeric-time-unit seconds or --numeric-time-unit excel-days explicitly. Source files are read-only.

## Statistics and outputs

The primary model is seconds ~ tool + C(case) + C(checker), using HC3 and use_t=True. The sensitivity model uses log(seconds). Detection is descriptive because repeated opportunities for the same errors are not independent errors. Assess model suitability before applying this design-specific analysis to another study.

Outputs include standardized reviews, per-method/case/checker summaries, coefficient tables, analysis_results.json, environment information, a figure and generated result text. Add --report to request the inherited Word report; its visual layout requires separate inspection in the intended authoring environment.

An explicit baseline JSON can be supplied to the underlying analyze_checker.py with --verify-reference. It is compared with the calculated results for that dataset and is not used to generate the statistics. No original clinical/review dataset is bundled. [Chinese guide](README.zh-CN.md).

## Copyright and authors

Copyright holder: Research and Development Center, Shanghai Proton and Heavy Ion Center. Software authors, in the supplied order: Ying Xing, Shuran Yang, Yinxiangzi Sheng. See [full attribution](../../AUTHORS.md) and [BSD 3-Clause licensing](../../LICENSING.md).
