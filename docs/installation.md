# Installation entry points

PlanCheck has two primary modules with different runtime requirements.

| Module | Setup instructions |
| --- | --- |
| TPS Auto Check | [TPS README](../scripts/raystation/README.md), [中文](../scripts/raystation/README.zh-CN.md), [configuration guide](tps/configuration.md) |
| Data Analysis | [Analysis README](../scripts/analysis/README.md), [中文](../scripts/analysis/README.zh-CN.md), [checker subcomponent](../scripts/checker_study/README.md) |

TPS execution uses the target RayStation IronPython/Windows .NET environment. Offline analyses use CPython 3.12 and requirements.txt. Installing offline requirements does not install or validate the TPS runtime.
