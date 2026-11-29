"""Compare chaining and linear-probing lookup costs at equal load factors."""

import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.hash_table import ChainingHashTable
from src.linear_probing import LinearProbingTable


CAPACITY = 4093
FAILURE_SEARCHES = 2000
RANDOM_SEED = 20261129
RESULTS_PATH = Path(__file__).with_name("comparison_results.csv")
GRAPH_PATH = Path(__file__).with_name("comparison_results.svg")


def random_url(rng, index, domain="example.com"):
    token = rng.getrandbits(128)
    return f"https://{domain}/{index:05x}-{token:032x}"


def measure_load_factor(target_alpha, keys, failure_queries):
    chaining = ChainingHashTable(capacity=CAPACITY, max_load=None)
    linear = LinearProbingTable(capacity=CAPACITY, max_load=None)

    for key in keys:
        chaining.put(key, key)
        linear.put(key, key)

    if len(chaining) != len(linear):
        raise RuntimeError("The two tables do not contain the same number of keys")

    chaining_success_cost = 0
    linear_success_cost = 0
    for key in keys:
        if chaining.get(key) != key:
            raise RuntimeError(f"Chaining returned an incorrect value for {key}")
        chaining_success_cost += chaining.last_cost
        if linear.get(key) != key:
            raise RuntimeError(f"Linear probing returned an incorrect value for {key}")
        linear_success_cost += linear.last_cost

    chaining_failure_cost = 0
    linear_failure_cost = 0
    for query in failure_queries:
        if query in chaining:
            raise RuntimeError(f"Generated unsuccessful query is present: {query}")
        chaining_failure_cost += chaining.last_cost
        if query in linear:
            raise RuntimeError(f"Generated unsuccessful query is present: {query}")
        linear_failure_cost += linear.last_cost

    alpha = len(keys) / CAPACITY
    return {
        "target_alpha": target_alpha,
        "alpha": alpha,
        "entries": len(keys),
        "successful_searches": len(keys),
        "chaining_success_measured": chaining_success_cost / len(keys),
        "chaining_success_theory": 1 + alpha / 2,
        "linear_success_measured": linear_success_cost / len(keys),
        "linear_success_theory": (1 + 1 / (1 - alpha)) / 2,
        "failed_searches": len(failure_queries),
        "chaining_failure_measured": chaining_failure_cost / len(failure_queries),
        "chaining_failure_theory": alpha,
        "linear_failure_measured": linear_failure_cost / len(failure_queries),
        "linear_failure_theory": (1 + 1 / (1 - alpha) ** 2) / 2,
    }


def write_csv(results):
    fields = (
        "target_alpha",
        "alpha",
        "capacity",
        "entries",
        "random_seed",
        "successful_searches",
        "chaining_success_measured_nodes",
        "chaining_success_theoretical_nodes",
        "linear_success_measured_slots",
        "linear_success_theoretical_slots",
        "failed_searches",
        "chaining_failure_measured_nodes",
        "chaining_failure_theoretical_nodes",
        "linear_failure_measured_slots",
        "linear_failure_theoretical_slots",
    )
    with RESULTS_PATH.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for result in results:
            row = {
                "target_alpha": f"{result['target_alpha']:.1f}",
                "alpha": f"{result['alpha']:.6f}",
                "capacity": CAPACITY,
                "entries": result["entries"],
                "random_seed": RANDOM_SEED,
                "successful_searches": result["successful_searches"],
                "chaining_success_measured_nodes": (
                    f"{result['chaining_success_measured']:.6f}"
                ),
                "chaining_success_theoretical_nodes": (
                    f"{result['chaining_success_theory']:.6f}"
                ),
                "linear_success_measured_slots": (
                    f"{result['linear_success_measured']:.6f}"
                ),
                "linear_success_theoretical_slots": (
                    f"{result['linear_success_theory']:.6f}"
                ),
                "failed_searches": result["failed_searches"],
                "chaining_failure_measured_nodes": (
                    f"{result['chaining_failure_measured']:.6f}"
                ),
                "chaining_failure_theoretical_nodes": (
                    f"{result['chaining_failure_theory']:.6f}"
                ),
                "linear_failure_measured_slots": (
                    f"{result['linear_failure_measured']:.6f}"
                ),
                "linear_failure_theoretical_slots": (
                    f"{result['linear_failure_theory']:.6f}"
                ),
            }
            writer.writerow(row)


def write_svg(results):
    width, height = 1200, 680
    panel_width = 520
    panel_starts = (55, 625)
    plot_top, plot_bottom = 105, 545
    plot_height = plot_bottom - plot_top
    x_max = 1.0
    series = (
        ("Chaining: measured", "chaining", "measured", "#176b3a", False),
        ("Chaining: theory", "chaining", "theory", "#74a889", True),
        ("Linear probing: measured", "linear", "measured", "#155e9f", False),
        ("Linear probing: theory", "linear", "theory", "#80a9d0", True),
    )
    panels = (
        (
            "Successful lookup cost",
            "success",
            "Average nodes compared / slots inspected",
        ),
        (
            "Unsuccessful lookup cost",
            "failure",
            "Average nodes compared / slots inspected",
        ),
    )
    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        "<title>Chaining and linear probing lookup cost comparison</title>",
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="sans-serif" fill="#222">',
        f'<text x="{width / 2}" y="28" text-anchor="middle" font-size="20">'
        "Hash table lookup cost by load factor</text>",
        f'<text x="{width / 2}" y="52" text-anchor="middle" font-size="13">'
        f"Capacity {CAPACITY}; random seed {RANDOM_SEED}</text>",
    ]

    for panel_index, (title, outcome, y_label) in enumerate(panels):
        panel_x = panel_starts[panel_index]
        plot_left, plot_right = panel_x + 65, panel_x + panel_width - 12
        plot_width = plot_right - plot_left
        value_keys = [
            f"{method}_{outcome}_{measure}"
            for _, method, measure, _, _ in series
        ]
        y_max = max(result[key] for result in results for key in value_keys) * 1.12

        def x_position(alpha):
            return plot_left + alpha / x_max * plot_width

        def y_position(value):
            return plot_bottom - value / y_max * plot_height

        elements.append(
            f'<text x="{(plot_left + plot_right) / 2:.1f}" y="82" '
            f'text-anchor="middle" font-size="16">{title}</text>'
        )
        for tick in range(6):
            value = y_max * tick / 5
            y = y_position(value)
            label = f"{value:.0f}" if y_max >= 10 else f"{value:.1f}"
            elements.extend(
                [
                    f'<line x1="{plot_left}" y1="{y:.1f}" '
                    f'x2="{plot_right}" y2="{y:.1f}" stroke="#ddd"/>',
                    f'<text x="{plot_left - 10}" y="{y + 4:.1f}" '
                    f'text-anchor="end" font-size="11">{label}</text>',
                ]
            )
        for tick in range(1, 10):
            alpha = tick / 10
            x = x_position(alpha)
            elements.extend(
                [
                    f'<line x1="{x:.1f}" y1="{plot_top}" '
                    f'x2="{x:.1f}" y2="{plot_bottom}" stroke="#eee"/>',
                    f'<text x="{x:.1f}" y="{plot_bottom + 20}" '
                    f'text-anchor="middle" font-size="11">{alpha:.1f}</text>',
                ]
            )
        elements.extend(
            [
                f'<line x1="{plot_left}" y1="{plot_bottom}" '
                f'x2="{plot_right}" y2="{plot_bottom}" stroke="#333"/>',
                f'<line x1="{plot_left}" y1="{plot_top}" '
                f'x2="{plot_left}" y2="{plot_bottom}" stroke="#333"/>',
                f'<text x="{(plot_left + plot_right) / 2:.1f}" '
                f'y="{plot_bottom + 43}" text-anchor="middle" font-size="13">'
                "Load factor (alpha)</text>",
                f'<text x="{panel_x + 15}" y="{(plot_top + plot_bottom) / 2}" '
                f'text-anchor="middle" font-size="11" '
                f'transform="rotate(-90 {panel_x + 15} '
                f'{(plot_top + plot_bottom) / 2})">{y_label}</text>',
            ]
        )

        for series_index, (label, method, measure, color, dashed) in enumerate(series):
            key = f"{method}_{outcome}_{measure}"
            points = [
                (x_position(result["alpha"]), y_position(result[key]))
                for result in results
            ]
            path = " ".join(
                f'{"M" if index == 0 else "L"} {x:.1f} {y:.1f}'
                for index, (x, y) in enumerate(points)
            )
            dash = ' stroke-dasharray="6 4"' if dashed else ""
            elements.append(
                f'<path d="{path}" fill="none" stroke="{color}" '
                f'stroke-width="2"{dash}/>'
            )
            for x, y in points:
                elements.append(
                    f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{color}"/>'
                )

            legend_x = panel_x + 65 + (0 if series_index % 2 == 0 else 250)
            legend_y = 600 + (series_index // 2) * 24
            elements.extend(
                [
                    f'<line x1="{legend_x}" y1="{legend_y}" '
                    f'x2="{legend_x + 24}" y2="{legend_y}" stroke="{color}" '
                    f'stroke-width="2"{dash}/>',
                    f'<text x="{legend_x + 30}" y="{legend_y + 4}" '
                    f'font-size="11">{label}</text>',
                ]
            )

    elements.extend(["</g>", "</svg>"])
    GRAPH_PATH.write_text("\n".join(elements) + "\n", encoding="utf-8")


def main():
    rng = random.Random(RANDOM_SEED)
    target_alphas = [step / 10 for step in range(1, 10)]
    max_entries = round(CAPACITY * target_alphas[-1])
    all_keys = [random_url(rng, index) for index in range(max_entries)]
    failures_rng = random.Random(RANDOM_SEED + 1)
    all_failure_queries = [
        random_url(failures_rng, index, domain="not-in-table.invalid")
        for index in range(FAILURE_SEARCHES)
    ]

    results = []
    for target_alpha in target_alphas:
        entry_count = round(CAPACITY * target_alpha)
        results.append(
            measure_load_factor(
                target_alpha,
                all_keys[:entry_count],
                all_failure_queries,
            )
        )

    write_csv(results)
    write_svg(results)
    print(f"Capacity: {CAPACITY}; random seed: {RANDOM_SEED}")
    print(
        " alpha | chaining success | linear success | "
        "chaining failure | linear failure (measured / theory)"
    )
    for result in results:
        print(
            f" {result['alpha']:.3f} | "
            f"{result['chaining_success_measured']:.3f} / "
            f"{result['chaining_success_theory']:.3f} | "
            f"{result['linear_success_measured']:.3f} / "
            f"{result['linear_success_theory']:.3f} | "
            f"{result['chaining_failure_measured']:.3f} / "
            f"{result['chaining_failure_theory']:.3f} | "
            f"{result['linear_failure_measured']:.3f} / "
            f"{result['linear_failure_theory']:.3f}"
        )
    print(f"Saved {RESULTS_PATH}")
    print(f"Saved {GRAPH_PATH}")


if __name__ == "__main__":
    main()
