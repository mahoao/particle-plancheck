# Analysis definitions

Log analyses use the raw records supplied by the caller. Runtime summaries use numeric duration values. Item-level status distributions and PAAD use valid PASS, WARN and FAIL observations for the applicable metric items.

PAAD = (WARN + FAIL) / (PASS + WARN + FAIL). Manual and display-only items do not enter this automated-status metric. The item definitions and applicability are implemented in scripts/analysis/plancheck_item_filters.py. Range-shifter absence makes the range-shifter item non-applicable while other beam items remain available. Unmapped item names are retained by the current module unless explicitly excluded; review item classification when adding new names.

Weekly and monthly analyses group recorded evaluations by ExportTime. Changes in the number and types of recorded evaluations affect these descriptive summaries. PAAD measures review-prompt frequency, not an independently adjudicated error rate.

The checker time model is seconds ~ tool + C(case) + C(checker), using HC3 robust covariance and use_t=True. The sensitivity model uses log(seconds). Detection is summarized descriptively; repeated error-detection opportunities are not independent errors for hypothesis testing. An optional baseline comparison can be requested with an explicitly supplied reference JSON for the same data.
