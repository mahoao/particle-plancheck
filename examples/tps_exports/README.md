# Synthetic TPS export examples

[automatic_example.csv](automatic_example.csv) and [confirmed_example.csv](confirmed_example.csv) are abbreviated, entirely invented six-row illustrations of the TPS writer's CSV format. They are not exported patient records or a target-RayStation validation result.

The automatic example has identical AutoResult/Result values. The confirmed example keeps AutoResult and changes manual/contextual Result values to final Pass/Fail decisions. Its automated Setup Beams failure remains Fail, illustrating that completing all decisions is different from all items passing. Summary Failed counts every non-PASS result, including WARN in the automatic example.

See [the full export specification](../../docs/tps/export_format.md) and [the TPS module README](../../scripts/raystation/README.md). Use [synthetic_raw_data.csv](../synthetic_raw_data.csv) for the complete offline demonstration with multiple dates and groups.
