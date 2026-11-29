"""Measure chaining-table lookup costs across load factors."""

import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.hash_table import HashTable


CAPACITY = 4093
FAILURE_SEARCHES = 2000
RANDOM_SEED = 20261129
RESULTS_PATH = Path(__file__).with_name("results.csv")
GRAPH_PATH = Path(__file__).with_name("results.svg")


def random_url(rng, index, domain="example.com"):
    token = rng.getrandbits(128)
    return f"https://{domain}/{index:05x}-{token:032x}"


def measure_load_factor(target_alpha, rng):
    entry_count = round(CAPACITY * target_alpha)
    table = HashTable(capacity=CAPACITY, max_load=None)
    urls = []

    for index in range(entry_count):
        url = random_url(rng, index)
        urls.append(url)
        table.put(url, index)

    successful_cost = 0
    for url in urls:
        table.get(url)
        successful_cost += table.last_cost

    unsuccessful_cost = 0
    for index in range(FAILURE_SEARCHES):
        url = random_url(rng, index, domain="not-in-table.invalid")
        if url in table:
            raise RuntimeError(f"Generated unsuccessful query is present: {url}")
        unsuccessful_cost += table.last_cost

    alpha = len(table) / CAPACITY
    return {
        "target_alpha": target_alpha,
        "alpha": alpha,
        "entries": len(table),
        "successful_searches": len(urls),
        "successful_average": successful_cost / len(urls),
        "successful_theory": 1 + alpha / 2,
        "unsuccessful_searches": FAILURE_SEARCHES,
        "unsuccessful_average": unsuccessful_cost / FAILURE_SEARCHES,
        "unsuccessful_theory": alpha,
    }


def write_csv(results):
    fields = (
        "target_alpha",
        "alpha",
        "entries",
        "successful_searches",
        "successful_average_nodes",
        "successful_theoretical_nodes",
        "unsuccessful_searches",
        "unsuccessful_average_nodes",
        "unsuccessful_theoretical_nodes",
    )
    with RESULTS_PATH.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for result in results:
            writer.writerow(
                {
                    "target_alpha": f"{result['target_alpha']:.2f}",
                    "alpha": f"{result['alpha']:.6f}",
                    "entries": result["entries"],
                    "successful_searches": result["successful_searches"],
                    "successful_average_nodes": (
                        f"{result['successful_average']:.6f}"
                    ),
                    "successful_theoretical_nodes": (
                        f"{result['successful_theory']:.6f}"
                    ),
                    "unsuccessful_searches": result["unsuccessful_searches"],
                    "unsuccessful_average_nodes": (
                        f"{result['unsuccessful_average']:.6f}"
                    ),
                    "unsuccessful_theoretical_nodes": (
                        f"{result['unsuccessful_theory']:.6f}"
                    ),
                }
            )


def write_svg(results):
    width, height = 1000, 620
    left, right, top, bottom = 82, 35, 40, 90
    plot_width = width - left - right
    plot_height = height - top - bottom
    x_max, y_max = 4.25, 5.25

    def x_position(alpha):
        return left + alpha / x_max * plot_width

    def y_position(value):
        return top + (y_max - value) / y_max * plot_height

    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        "<title>Chaining hash table lookup cost by load factor</title>",
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="sans-serif" fill="#222">',
        '<text x="500" y="25" text-anchor="middle" font-size="18">'
        "Lookup cost by load factor (capacity 4093)</text>",
    ]

    for tick in range(6):
        y = y_position(tick)
        elements.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_width}" '
            f'y2="{y:.1f}" stroke="#ddd"/>'
        )
        elements.append(
            f'<text x="{left - 12}" y="{y + 5:.1f}" text-anchor="end" '
            f'font-size="12">{tick}</text>'
        )

    for tick in range(5):
        x = x_position(tick)
        elements.append(
            f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" '
            f'y2="{top + plot_height}" stroke="#eee"/>'
        )
        elements.append(
            f'<text x="{x:.1f}" y="{top + plot_height + 22}" '
            f'text-anchor="middle" font-size="12">{tick}</text>'
        )

    elements.extend(
        [
            f'<line x1="{left}" y1="{top + plot_height}" '
            f'x2="{left + plot_width}" y2="{top + plot_height}" '
            'stroke="#333"/>',
            f'<line x1="{left}" y1="{top}" x2="{left}" '
            f'y2="{top + plot_height}" stroke="#333"/>',
            f'<text x="{left + plot_width / 2:.1f}" '
            f'y="{height - 18}" text-anchor="middle" font-size="14">'
            "Load factor (alpha)</text>",
            f'<text x="20" y="{top + plot_height / 2:.1f}" '
            f'text-anchor="middle" font-size="14" '
            f'transform="rotate(-90 20 {top + plot_height / 2:.1f})">'
            "Average nodes compared</text>",
        ]
    )

    series = (
        ("Successful: measured", "successful_average", "#176b3a", False),
        ("Successful: theory 1 + alpha/2", "successful_theory", "#74a889", True),
        ("Unsuccessful: measured", "unsuccessful_average", "#175fa6", False),
        ("Unsuccessful: theory alpha", "unsuccessful_theory", "#e08a24", True),
    )
    for label, key, color, dashed in series:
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

    legend_x, legend_y = left + 10, top + 16
    for index, (label, _, color, dashed) in enumerate(series):
        y = legend_y + index * 21
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        elements.append(
            f'<line x1="{legend_x}" y1="{y}" x2="{legend_x + 28}" '
            f'y2="{y}" stroke="{color}" stroke-width="2"{dash}/>'
        )
        elements.append(
            f'<text x="{legend_x + 36}" y="{y + 4}" font-size="12">'
            f"{label}</text>"
        )

    elements.extend(["</g>", "</svg>"])
    GRAPH_PATH.write_text("\n".join(elements) + "\n", encoding="utf-8")


def print_comparison_table(results):
    print(
        " alpha | successful (measured / theory) | "
        "unsuccessful (measured / theory)"
    )
    for result in results:
        print(
            f" {result['alpha']:5.3f} | "
            f"{result['successful_average']:8.3f} / "
            f"{result['successful_theory']:8.3f} | "
            f"{result['unsuccessful_average']:8.3f} / "
            f"{result['unsuccessful_theory']:8.3f}"
        )


def main():
    rng = random.Random(RANDOM_SEED)
    results = [
        measure_load_factor(step / 4, rng)
        for step in range(1, 17)
    ]
    write_csv(results)
    write_svg(results)
    print(f"Random seed: {RANDOM_SEED}")
    print_comparison_table(results)
    print(f"Saved {RESULTS_PATH}")
    print(f"Saved {GRAPH_PATH}")


if __name__ == "__main__":
    main()
