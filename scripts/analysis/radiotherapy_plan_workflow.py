# -*- coding: utf-8 -*-
"""Generate the institutional radiotherapy planning workflow diagram.

The figure intentionally contains only the hospital workflow.  The blue
annotation box, the planner-side self-check script, and the script-specific
alert/correction branch from the reference figure are omitted.

Compatible with Python 3.8.
"""

import argparse
import os
from typing import Optional, Sequence, Tuple

import matplotlib

# Use a non-interactive backend so the script also works on headless machines.
matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon


Point = Tuple[float, float]


def add_process_box(
    ax: plt.Axes,
    center: Point,
    text: str,
    width: float,
    height: float = 0.86,
) -> None:
    """Draw a rounded white process box in the reference-image style."""
    x, y = center
    box = FancyBboxPatch(
        (x - width / 2.0, y - height / 2.0),
        width,
        height,
        boxstyle="round,pad=0.04,rounding_size=0.13",
        facecolor="white",
        edgecolor="#333333",
        linewidth=1.45,
        joinstyle="round",
        zorder=3,
    )
    ax.add_patch(box)
    ax.text(
        x,
        y,
        text,
        ha="center",
        va="center",
        fontsize=12.2,
        color="#222222",
        family="DejaVu Sans",
        zorder=4,
    )


def add_decision(
    ax: plt.Axes,
    center: Point,
    text: str,
    width: float = 5.25,
    height: float = 1.12,
) -> None:
    """Draw a diamond-shaped decision node."""
    x, y = center
    vertices = [
        (x, y + height / 2.0),
        (x + width / 2.0, y),
        (x, y - height / 2.0),
        (x - width / 2.0, y),
    ]
    diamond = Polygon(
        vertices,
        closed=True,
        facecolor="white",
        edgecolor="#333333",
        linewidth=1.45,
        joinstyle="miter",
        zorder=3,
    )
    ax.add_patch(diamond)
    ax.text(
        x,
        y,
        text,
        ha="center",
        va="center",
        fontsize=11.5,
        color="#222222",
        family="DejaVu Sans",
        zorder=4,
    )


def add_arrow(
    ax: plt.Axes,
    start: Point,
    end: Point,
    connectionstyle: str = "arc3",
) -> None:
    """Draw a filled black workflow arrow."""
    arrow = FancyArrowPatch(
        start,
        end,
        arrowstyle="-|>",
        mutation_scale=13.0,
        linewidth=1.35,
        color="#111111",
        connectionstyle=connectionstyle,
        shrinkA=0,
        shrinkB=0,
        zorder=2,
    )
    ax.add_patch(arrow)


def add_return_branch(ax: plt.Axes) -> None:
    """Draw the review-failure branch back to treatment planning."""
    # Diamond right tip -> upward return line -> planner box right edge.
    ax.plot(
        [7.63, 8.82, 8.82],
        [4.46, 4.46, 10.50],
        color="#111111",
        linewidth=1.35,
        solid_capstyle="butt",
        solid_joinstyle="miter",
        zorder=1,
    )
    add_arrow(ax, (8.82, 10.50), (7.27, 10.50))
    ax.text(
        7.77,
        4.76,
        "No",
        ha="center",
        va="center",
        fontsize=11.2,
        color="#222222",
        family="DejaVu Sans",
        zorder=4,
    )


def create_workflow_figure() -> plt.Figure:
    """Build and return the radiotherapy workflow figure."""
    fig, ax = plt.subplots(figsize=(5.0, 8.0), facecolor="white")
    ax.set_xlim(0.7, 9.3)
    ax.set_ylim(1.0, 15.0)
    ax.set_aspect("equal")
    ax.axis("off")

    # Process nodes retained from the institutional workflow.
    add_process_box(ax, (5.0, 14.25), "CT simulation", 3.55)
    add_process_box(ax, (5.0, 12.40), "Physician contouring", 3.55)
    add_process_box(ax, (5.0, 10.50), "Planner treatment planning", 4.55)
    add_process_box(ax, (5.0, 8.48), "Physician Plan approval", 4.30)
    add_process_box(ax, (5.0, 6.53), "Initial physics plan review", 4.30)
    add_decision(ax, (5.0, 4.46), "Physics review passed?")
    add_process_box(ax, (5.0, 2.30), "Send to treatment", 3.55)

    # Main vertical workflow.
    add_arrow(ax, (5.0, 13.82), (5.0, 12.83))
    add_arrow(ax, (5.0, 11.97), (5.0, 10.93))
    add_arrow(ax, (5.0, 10.07), (5.0, 8.91))
    add_arrow(ax, (5.0, 8.05), (5.0, 6.96))
    add_arrow(ax, (5.0, 6.10), (5.0, 5.02))
    add_arrow(ax, (5.0, 3.90), (5.0, 2.73))

    # Review outcome labels and the correction loop.
    ax.text(
        5.38,
        3.62,
        "Yes",
        ha="left",
        va="center",
        fontsize=11.2,
        color="#222222",
        family="DejaVu Sans",
        zorder=4,
    )
    add_return_branch(ax)

    fig.subplots_adjust(left=0.03, right=0.97, bottom=0.025, top=0.985)
    return fig


def save_figure(
    png_path: str,
    svg_path: Optional[str] = None,
    dpi: int = 300,
) -> None:
    """Render the workflow and save PNG plus an optional SVG copy."""
    fig = create_workflow_figure()

    png_dir = os.path.dirname(os.path.abspath(png_path))
    os.makedirs(png_dir, exist_ok=True)
    fig.savefig(
        png_path,
        dpi=dpi,
        facecolor="white",
        bbox_inches="tight",
        pad_inches=0.04,
    )

    if svg_path:
        svg_dir = os.path.dirname(os.path.abspath(svg_path))
        os.makedirs(svg_dir, exist_ok=True)
        fig.savefig(
            svg_path,
            facecolor="white",
            bbox_inches="tight",
            pad_inches=0.04,
        )

    plt.close(fig)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(
        description="Generate the institutional radiotherapy plan workflow."
    )
    parser.add_argument(
        "--output",
        default=os.path.join(script_dir, "radiotherapy_plan_workflow.png"),
        help="PNG output path (default: next to this script).",
    )
    parser.add_argument(
        "--svg-output",
        default=os.path.join(script_dir, "radiotherapy_plan_workflow.svg"),
        help="SVG output path; pass an empty string to disable SVG output.",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=300,
        help="PNG resolution in dots per inch (default: 300).",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    if args.dpi <= 0:
        raise ValueError("--dpi must be greater than zero")

    svg_path = args.svg_output if args.svg_output else None
    save_figure(args.output, svg_path=svg_path, dpi=args.dpi)
    print("PNG written to: %s" % os.path.abspath(args.output))
    if svg_path:
        print("SVG written to: %s" % os.path.abspath(svg_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
