# Rule and metric documentation

TPS checking rules are described in [the TPS module README](../scripts/raystation/README.md) and [configuration guide](tps/configuration.md). Their implementation remains in the 11.6/11.7 source files. The local verification procedure is [here](tps/local_validation.md).

Offline metric definitions are described in [analysis definitions](analysis.md), with component instructions in [the analysis README](../scripts/analysis/README.md). The classification module supplies name aliases and metric applicability; [rule_inventory.csv](rule_inventory.csv) lists its metadata entries. A displayed TPS row and its role in an offline metric must be interpreted using the corresponding definitions.
