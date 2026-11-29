"""Measure separate-chaining probes at several fixed-table load factors."""

import csv
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hash_table import HashTable


BUCKET_COUNT = 4093
LOAD_FACTORS = tuple(step / 4 for step in range(1, 17))
RANDOM_SEED = 2026
FAILED_QUERY_COUNT = BUCKET_COUNT
CSV_PATH = Path(__file__).resolve().parent / "results.csv"
SVG_PATH = Path(__file__).resolve().parent / "probe_results.svg"
CSV_FIELDS = (
    "target_load_factor",
    "actual_load_factor",
    "item_count",
    "successful_observed",
    "successful_theoretical",
    "unsuccessful_observed",
    "unsuccessful_theoretical",
)


def _count_probes(table: HashTable, key: str, expected_found: bool) -> int:
    """Count chain nodes compared for one lookup in the table."""
    index = table._bucket_index(key)
    entry = table.buckets[index]
    probes = 0
    while entry is not None:
        probes += 1
        if entry.key == key:
            if not expected_found:
                raise AssertionError("an unsuccessful query matched an inserted key")
            return probes
        entry = entry.next

    if expected_found:
        raise AssertionError("a successful query was not found in the table")
    return probes


def _make_url(rng: random.Random, index: int) -> str:
    token = rng.getrandbits(128)
    return f"https://example.com/{token:032x}/{index}"


def measure_load_factors() -> list[dict[str, float | int]]:
    rng = random.Random(RANDOM_SEED)
    table = HashTable(bucket_count=BUCKET_COUNT, max_load=None)
    inserted_urls: list[str] = []
    results: list[dict[str, float | int]] = []

    for target_load in LOAD_FACTORS:
        target_item_count = round(target_load * BUCKET_COUNT)
        while len(inserted_urls) < target_item_count:
            index = len(inserted_urls)
            url = _make_url(rng, index)
            table[url] = index
            inserted_urls.append(url)

        actual_load = len(inserted_urls) / BUCKET_COUNT
        successful_probes = sum(
            _count_probes(table, url, expected_found=True)
            for url in inserted_urls
        )
        failed_probes = sum(
            _count_probes(
                table,
                f"https://missing.example/{rng.getrandbits(128):032x}/{index}",
                expected_found=False,
            )
            for index in range(FAILED_QUERY_COUNT)
        )
        results.append(
            {
                "target_load_factor": target_load,
                "actual_load_factor": actual_load,
                "item_count": len(inserted_urls),
                "successful_observed": successful_probes / len(inserted_urls),
                "successful_theoretical": 1 + actual_load / 2,
                "unsuccessful_observed": failed_probes / FAILED_QUERY_COUNT,
                "unsuccessful_theoretical": actual_load,
            }
        )

    return results


def write_csv(results: list[dict[str, float | int]]) -> None:
    with CSV_PATH.open("w", newline="", encoding="utf-8") as result_file:
        writer = csv.DictWriter(
            result_file, fieldnames=CSV_FIELDS, lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(results)


def write_svg(results: list[dict[str, float | int]]) -> None:
    width = 960
    height = 560
    left = 90
    right = 35
    top = 65
    bottom = 85
    plot_width = width - left - right
    plot_height = height - top - bottom
    max_value = max(
        float(row[field])
        for row in results
        for field in (
            "successful_observed",
            "successful_theoretical",
            "unsuccessful_observed",
            "unsuccessful_theoretical",
        )
    )
    y_max = max(5, math.ceil(max_value))

    def x_position(load_factor: float) -> float:
        return left + load_factor / 4 * plot_width

    def y_position(value: float) -> float:
        return top + (y_max - value) / y_max * plot_height

    series = (
        ("successful_observed", "Successful, observed", "#2563eb", False),
        ("successful_theoretical", "Successful, theory", "#2563eb", True),
        ("unsuccessful_observed", "Unsuccessful, observed", "#dc2626", False),
        ("unsuccessful_theoretical", "Unsuccessful, theory", "#dc2626", True),
    )
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="480" y="30" text-anchor="middle" font-family="sans-serif" '
        'font-size="20">Hash-table lookup probes vs. load factor</text>',
    ]

    for tick in range(y_max + 1):
        y = y_position(float(tick))
        parts.extend(
            (
                f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" '
                f'y2="{y:.1f}" stroke="#e5e7eb"/>',
                f'<text x="{left - 12}" y="{y + 5:.1f}" text-anchor="end" '
                f'font-family="sans-serif" font-size="12">{tick}</text>',
            )
        )

    for tick in range(5):
        x = x_position(float(tick))
        parts.extend(
            (
                f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" '
                f'y2="{height - bottom}" stroke="#e5e7eb"/>',
                f'<text x="{x:.1f}" y="{height - bottom + 24}" '
                f'text-anchor="middle" font-family="sans-serif" '
                f'font-size="12">{tick}</text>',
            )
        )

    parts.extend(
        (
            f'<line x1="{left}" y1="{top}" x2="{left}" y2="{height - bottom}" '
            'stroke="#111827"/>',
            f'<line x1="{left}" y1="{height - bottom}" x2="{width - right}" '
            f'y2="{height - bottom}" stroke="#111827"/>',
            f'<text x="{left + plot_width / 2}" y="{height - 28}" '
            'text-anchor="middle" font-family="sans-serif" font-size="14">'
            'Load factor (α)</text>',
            f'<text x="22" y="{top + plot_height / 2}" '
            f'transform="rotate(-90 22 {top + plot_height / 2})" '
            'text-anchor="middle" font-family="sans-serif" font-size="14">'
            'Average nodes compared</text>',
        )
    )

    legend_positions = (105, 310, 515, 730)
    for series_index, (field, label, color, dashed) in enumerate(series):
        points = " ".join(
            f"{x_position(float(row['actual_load_factor'])):.1f},"
            f"{y_position(float(row[field])):.1f}"
            for row in results
        )
        dash_attribute = ' stroke-dasharray="7 5"' if dashed else ""
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{color}" '
            f'stroke-width="2"{dash_attribute}/>'
        )
        if not dashed:
            for row in results:
                parts.append(
                    f'<circle cx="{x_position(float(row["actual_load_factor"])):.1f}" '
                    f'cy="{y_position(float(row[field])):.1f}" r="2.5" '
                    f'fill="{color}"/>'
                )
        legend_x = legend_positions[series_index]
        legend_y = 48
        dash_attribute = ' stroke-dasharray="7 5"' if dashed else ""
        parts.extend(
            (
                f'<line x1="{legend_x}" y1="{legend_y}" x2="{legend_x + 28}" '
                f'y2="{legend_y}" stroke="{color}" stroke-width="2"{dash_attribute}/>',
                f'<text x="{legend_x + 35}" y="{legend_y + 4}" '
                f'font-family="sans-serif" font-size="12">{label}</text>',
            )
        )

    parts.append("</svg>")
    SVG_PATH.write_text("\n".join(parts) + "\n", encoding="utf-8")


def print_table(results: list[dict[str, float | int]]) -> None:
    print(
        "target α | items | actual α | success observed / theory"
        " | failure observed / theory"
    )
    for row in results:
        print(
            f"{row['target_load_factor']:8.2f} | {row['item_count']:5d} | "
            f"{row['actual_load_factor']:8.4f} | "
            f"{row['successful_observed']:7.3f} / "
            f"{row['successful_theoretical']:7.3f} | "
            f"{row['unsuccessful_observed']:7.3f} / "
            f"{row['unsuccessful_theoretical']:7.3f}"
        )


def main() -> None:
    results = measure_load_factors()
    write_csv(results)
    write_svg(results)
    print_table(results)
    print(f"\nWrote {CSV_PATH}")
    print(f"Wrote {SVG_PATH}")


if __name__ == "__main__":
    main()
