#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Shared item classification and PAAD exclusion rules.

Classification source:
    plan check/classification.docx

PAAD-related analyses exclude:
    1) Manual checks.
    2) Display-only rows.
    3) Project-specific non-actionable or unstable rows listed below.

The primary PAAD denominator is restricted to PASS/WARN/FAIL after these item
exclusions. N/A, SKIP, EMPTY, missing, or other statuses should be audited
separately rather than included in the primary denominator.
"""

import re


EXCLUDED_PAAD_CHECK_MODES = {"manual", "display only"}
PRIMARY_VALID_RESULTS = {"PASS", "WARN", "FAIL"}


EXPLICIT_PAAD_EXCLUDED_ITEMS = {
    # Non-actionable / always-warning rows from item-level PAAD plots.
    "CT Data Collection Diameter",
    "Robust Optimization ROI Check",
    "CT Reconstruction Diameter",
    "CT Rows/Cols/PixelSpacing",
    "Dose per Fraction(cGy)",
    "PV Points' Name",
    "Prescribed Dose(cGy)",
    "RO Position Uncertainty (cm)",
    "CT FOV calculated",
    "Robustness Parameters",

    # Contour-complexity information is outside this alert metric.
    "ROI over Max Points",

    # CT acquisition or display/time rows not suitable for PAAD.
    "CT Kernel",
    "CT KVP",
    "CT FOV (mm)",
    "CT FOV",
    "Total BeamSet Time(min)",
    "BeamSet Time",
    "BeamSet Time(min)",
    "Beam Time(min)",
    "Beam Time",
    "Beamtime",

}


def normalize_item_key(item):
    if item is None:
        return ""
    text = str(item).strip()
    if text.endswith(":"):
        text = text[:-1].strip()
    text = text.replace(chr(8211), "-").replace(chr(8212), "-")
    text = text.replace("[", "(").replace("]", ")")
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def normalize_result_status(result):
    return (str(result).strip().upper() if result is not None else "") or "EMPTY"


def is_primary_valid_result(result):
    return normalize_result_status(result) in PRIMARY_VALID_RESULTS


def _row(level, item, severity, check_mode):
    return {
        "Level": level,
        "Item": item,
        "Severity": severity,
        "Check Mode": check_mode,
    }


CLASSIFICATION_ROWS = [
    _row("Basic Information", "Patient Name", "Clinical-Critical", "Manual"),
    _row("Basic Information", "Patient ID", "Clinical-Critical", "Manual"),
    _row("Basic Information", "Patient Gender", "Clinical-Critical", "Manual"),
    _row("Basic Information", "Date of Birth", "Clinical-Critical", "Manual"),
    _row("Plan-level", "Plan Name", "Administrative", "Fully Automated"),
    _row("Plan-level", "CT Name", "Administrative", "Manual"),
    _row("Plan-level", "CT Date", "Administrative", "Manual"),
    _row("Plan-level", "Laser Points", "Clinical-Critical", "Fully Automated"),
    _row("Plan-level", "PV Points", "Plan-Affecting", "Fully Automated"),
    _row("Plan-level", "PV Points Name", "Administrative", "Semi-Automated"),
    _row("Plan-level", "CT-Stopping Power Ratio", "Plan-Affecting", "Semi-Automated"),
    _row("Plan-level", "Patient Position", "Clinical-Critical", "Fully Automated"),
    _row("Plan-level", "ROI over Max Points", "Administrative", "Semi-Automated"),
    _row("Beam Set-level", "Beam Set Name", "Administrative", "Fully Automated"),
    _row("Beam Set-level", "Modality", "Clinical-Critical", "Manual"),
    _row("Beam Set-level", "Dose Grid (mm)", "Plan-Affecting", "Manual"),
    _row("Beam Set-level", "Gating", "Clinical-Critical", "Manual"),
    _row("Beam Set-level", "Target ROI", "Clinical-Critical", "Manual"),
    _row("Beam Set-level", "Prescribed Dose (Gy[RBE])", "Clinical-Critical", "Manual"),
    _row("Beam Set-level", "Number of Fractions", "Clinical-Critical", "Manual"),
    _row("Beam Set-level", "Dose per Fraction (Gy[RBE])", "Clinical-Critical", "Manual"),
    _row("Beam Set-level", "Setup Beams", "Administrative", "Fully Automated"),
    _row("Beam Set-level", "RO Density Uncertainty (%)", "Plan-Affecting", "Fully Automated"),
    _row("Beam Set-level", "RO Position Uncertainty (cm)", "Plan-Affecting", "Semi-Automated"),
    _row("Beam Set-level", "Robust Optimization ROI", "Plan-Affecting", "Semi-Automated"),
    _row("Beam Set-level", "Gantry Angle (deg)", "Clinical-Critical", "Fully Automated"),
    _row("Beam-level", "Beam Name", "Administrative", "Display Only"),
    _row("Beam-level", "Beam Time", "Administrative", "Display Only"),
    _row("Beam-level", "Range Shifter (gantry-dependent)", "Clinical-Critical", "Fully Automated"),
    _row("Beam-level", "Air Gap Min (cm)", "Plan-Affecting", "Manual"),
    _row("Beam-level", "Snout Position (cm)", "Plan-Affecting", "Fully Automated"),
    _row("Beam-level", "Couch Rotation Angle (deg)", "Clinical-Critical", "Fully Automated"),
    _row("Beam-level", "Spot Tune ID", "Clinical-Critical", "Semi-Automated"),
    _row("Beam-level", "Spot Pattern", "Plan-Affecting", "Fully Automated"),
    _row("Beam-level", "Energy Layer Spacing", "Plan-Affecting", "Semi-Automated"),
    _row("Beam-level", "Spot Spacing", "Plan-Affecting", "Semi-Automated"),
    _row("Beam-level", "Target Margins (Lateral)", "Plan-Affecting", "Semi-Automated"),
    _row("Beam-level", "Min Spot (10^6 NP/fx)", "Clinical-Critical", "Fully Automated"),
]


ITEM_METADATA = {}
for row in CLASSIFICATION_ROWS:
    ITEM_METADATA[normalize_item_key(row["Item"])] = row


ALIASES = {
    "BeamSet Name": "Beam Set Name",
    "CT Stopping Power Ratio": "CT-Stopping Power Ratio",
    "CT-Stopping Power Ratio": "CT-Stopping Power Ratio",
    "Range Shifter (by gantry match)": "Range Shifter (gantry-dependent)",
    "Target margins Lateral": "Target Margins (Lateral)",
    "Prescribed Dose(Gy(RBE))": "Prescribed Dose (Gy[RBE])",
    "Dose per Fraction(Gy(RBE))": "Dose per Fraction (Gy[RBE])",
    "Dose Grid(mm)": "Dose Grid (mm)",
    "Robust Optimization ROI Check": "Robust Optimization ROI",
    "Gantry angle(deg)": "Gantry Angle (deg)",
    "Min spot (10^6 NP/fx)": "Min Spot (10^6 NP/fx)",
    "Beamtime": "Beam Time",
    "Beam Time": "Beam Time",
}


for alias, canonical in ALIASES.items():
    meta = ITEM_METADATA.get(normalize_item_key(canonical))
    if meta is not None:
        ITEM_METADATA[normalize_item_key(alias)] = meta


EXPLICIT_PAAD_EXCLUDED_KEYS = {
    normalize_item_key(item) for item in EXPLICIT_PAAD_EXCLUDED_ITEMS
}

RANGE_SHIFTER_KEYS = {
    normalize_item_key("Range Shifter (by gantry match)"),
    normalize_item_key("Range Shifter (gantry-dependent)"),
}

RANGE_SHIFTER_ABSENT_VALUES = {
    "", "none", "no", "off", "false", "n/a", "na", "null", "0",
}


def get_item_metadata(item):
    return ITEM_METADATA.get(normalize_item_key(item))


def should_exclude_from_paad(item):
    if normalize_item_key(item) in EXPLICIT_PAAD_EXCLUDED_KEYS:
        return True
    meta = get_item_metadata(item)
    if meta is None:
        return False
    return meta.get("Check Mode", "").strip().lower() in EXCLUDED_PAAD_CHECK_MODES


def is_range_shifter_absent(value):
    text = str(value).strip().lower() if value is not None else ""
    text = re.sub(r"\s+", " ", text)
    return text in RANGE_SHIFTER_ABSENT_VALUES or text.startswith("none")


def should_exclude_record_from_paad(item, value=None):
    """Row-aware PAAD exclusion, including conditional Range Shifter use."""
    if (
        normalize_item_key(item) in RANGE_SHIFTER_KEYS
        and is_range_shifter_absent(value)
    ):
        return True
    return should_exclude_from_paad(item)


def paad_exclusion_reason(item):
    if normalize_item_key(item) in EXPLICIT_PAAD_EXCLUDED_KEYS:
        return "Explicitly excluded: non-actionable, display/time, or unstable rule definition"
    meta = get_item_metadata(item)
    if meta is None:
        return ""
    mode = meta.get("Check Mode", "")
    if mode.strip().lower() in EXCLUDED_PAAD_CHECK_MODES:
        return mode
    return ""


def filter_paad_records(records, item_field="Item", value_field="Value"):
    return [
        row for row in records
        if not should_exclude_record_from_paad(
            row.get(item_field, ""), row.get(value_field, "")
        )
    ]
