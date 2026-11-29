"""Compare separate chaining and linear probing across load factors."""

import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hash_table import HashTable
from linear_probing_hash_table import LinearProbingHashTable


BUCKET_COUNT = 4093
LOAD_FACTORS = tuple(step / 10 for step in range(1, 10))
RANDOM_SEED = 2026
FAILED_QUERY_COUNT = BUCKET_COUNT
CSV_PATH = Path(__file__).resolve().parent / "compare_results.csv"
SVG_PATH = Path(__file__).resolve().parent / "compare_results.svg"
CSV_FIELDS = (
    "target_load_factor",
    "actual_load_factor",
    "item_count",
    "bucket_count",
    "chaining_success_observed",
    "chaining_success_theoretical",
    "chaining_failure_observed",
    "chaining_failure_theoretical",
    "linear_success_observed",
    "linear_success_theoretical",
    "linear_failure_observed",
    "linear_failure_theoretical",
)


def _make_url(rng: random.Random, index: int, host: str) -> str:
    token = rng.getrandbits(128)
    return f"https://{host}/{token:032x}/{index}"


def _count_chaining_probes(
    table: HashTable, key: str, expected_found: bool
) -> int:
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


def _count_linear_probes(
    table: LinearProbingHashTable, key: str, expected_found: bool
) -> int:
    bucket_count = len(table.buckets)
    index = table._bucket_index(key)
    probes = 0
    for _ in range(bucket_count):
        probes += 1
        slot = table.buckets[index]
        if slot is None:
            if expected_found:
                raise AssertionError("a successful query hit an empty slot")
            return probes
        if slot.key == key:
            if not expected_found:
                raise AssertionError("an unsuccessful query matched an inserted key")
            return probes
        index = (index + 1) % bucket_count

    if expected_found:
        raise AssertionError("a successful query was not found in the table")
    return probes


def measure_load_factors() -> list[dict[str, float | int]]:
    rng = random.Random(RANDOM_SEED)
    failed_query_rng = random.Random(RANDOM_SEED + 1)
    chaining_table = HashTable(bucket_count=BUCKET_COUNT, max_load=None)
    linear_table = LinearProbingHashTable(
        bucket_count=BUCKET_COUNT, max_load=None
    )
    inserted_urls: list[str] = []
    failed_queries = [
        _make_url(failed_query_rng, index, "missing.example")
        for index in range(FAILED_QUERY_COUNT)
    ]
    results: list[dict[str, float | int]] = []

    for target_load in LOAD_FACTORS:
        target_item_count = round(target_load * BUCKET_COUNT)
        while len(inserted_urls) < target_item_count:
            index = len(inserted_urls)
            url = _make_url(rng, index, "example.com")
            chaining_table[url] = index
            linear_table[url] = index
            inserted_urls.append(url)

        if len(chaining_table) != len(inserted_urls) or len(linear_table) != len(
            inserted_urls
        ):
            raise RuntimeError("hash table sizes do not match inserted key count")
        if (
            len(chaining_table.buckets) != BUCKET_COUNT
            or len(linear_table.buckets) != BUCKET_COUNT
        ):
            raise RuntimeError("a table resized despite max_load=None")

        actual_load = len(inserted_urls) / BUCKET_COUNT
        chaining_success = sum(
            _count_chaining_probes(chaining_table, url, expected_found=True)
            for url in inserted_urls
        ) / len(inserted_urls)
        chaining_failure = sum(
            _count_chaining_probes(
                chaining_table, url, expected_found=False
            )
            for url in failed_queries
        ) / len(failed_queries)
        linear_success = sum(
            _count_linear_probes(linear_table, url, expected_found=True)
            for url in inserted_urls
        ) / len(inserted_urls)
        linear_failure = sum(
            _count_linear_probes(linear_table, url, expected_found=False)
            for url in failed_queries
        ) / len(failed_queries)

        results.append(
            {
                "target_load_factor": target_load,
                "actual_load_factor": actual_load,
                "item_count": len(inserted_urls),
                "bucket_count": BUCKET_COUNT,
                "chaining_success_observed": chaining_success,
                "chaining_success_theoretical": 1 + actual_load / 2,
                "chaining_failure_observed": chaining_failure,
                "chaining_failure_theoretical": actual_load,
                "linear_success_observed": linear_success,
                "linear_success_theoretical": (
                    1 + 1 / (1 - actual_load)
                )
                / 2,
                "linear_failure_observed": linear_failure,
                "linear_failure_theoretical": (
                    1 + 1 / (1 - actual_load) ** 2
                )
                / 2,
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


def _draw_panel(
    parts: list[str],
    results: list[dict[str, float | int]],
    x: int,
    y: int,
    width: int,
    height: int,
    title: str,
    observed_field: str,
    theoretical_field: str,
) -> None:
    left = 58
    right = 18
    top = 40
    bottom = 52
    plot_width = width - left - right
    plot_height = height - top - bottom
    max_value = max(
        float(row[field])
        for row in results
        for field in (observed_field, theoretical_field)
    )
    y_max = max_value * 1.12

    def x_position(load_factor: float) -> float:
        return x + left + load_factor / 0.9 * plot_width

    def y_position(value: float) -> float:
        return y + top + (y_max - value) / y_max * plot_height

    parts.append(
        f'<text x="{x + width / 2}" y="{y + 22}" text-anchor="middle" '
        f'font-family="sans-serif" font-size="16">{title}</text>'
    )

    for tick in range(5):
        value = y_max * tick / 4
        tick_y = y_position(value)
        parts.extend(
            (
                f'<line x1="{x + left}" y1="{tick_y:.1f}" '
                f'x2="{x + width - right}" y2="{tick_y:.1f}" '
                'stroke="#e5e7eb"/>',
                f'<text x="{x + left - 8}" y="{tick_y + 4:.1f}" '
                'text-anchor="end" font-family="sans-serif" '
                f'font-size="10">{value:.1f}</text>',
            )
        )

    for tick in range(10):
        load_factor = tick / 10
        tick_x = x_position(load_factor)
        parts.extend(
            (
                f'<line x1="{tick_x:.1f}" y1="{y + top}" '
                f'x2="{tick_x:.1f}" y2="{y + height - bottom}" '
                'stroke="#f3f4f6"/>',
                f'<text x="{tick_x:.1f}" y="{y + height - bottom + 16}" '
                'text-anchor="middle" font-family="sans-serif" '
                f'font-size="10">{load_factor:.1f}</text>',
            )
        )

    parts.extend(
        (
            f'<line x1="{x + left}" y1="{y + top}" '
            f'x2="{x + left}" y2="{y + height - bottom}" stroke="#111827"/>',
            f'<line x1="{x + left}" y1="{y + height - bottom}" '
            f'x2="{x + width - right}" y2="{y + height - bottom}" '
            'stroke="#111827"/>',
            f'<text x="{x + width / 2}" y="{y + height - 8}" '
            'text-anchor="middle" font-family="sans-serif" '
            'font-size="12">Load factor (α)</text>',
            f'<text x="{x + 14}" y="{y + height / 2}" '
            f'transform="rotate(-90 {x + 14} {y + height / 2})" '
            'text-anchor="middle" font-family="sans-serif" '
            'font-size="12">Average probes</text>',
        )
    )

    series = (
        (observed_field, "#2563eb", ""),
        (theoretical_field, "#dc2626", ' stroke-dasharray="7 5"'),
    )
    for field, color, dash in series:
        points = " ".join(
            f"{x_position(float(row['target_load_factor'])):.1f},"
            f"{y_position(float(row[field])):.1f}"
            for row in results
        )
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{color}" '
            f'stroke-width="2"{dash}/>'
        )
        if field == observed_field:
            for row in results:
                parts.append(
                    f'<circle cx="{x_position(float(row["target_load_factor"])):.1f}" '
                    f'cy="{y_position(float(row[field])):.1f}" r="2.5" '
                    f'fill="{color}"/>'
                )

    legend_y = y + top + 8
    parts.extend(
        (
            f'<line x1="{x + width - 190}" y1="{legend_y}" '
            f'x2="{x + width - 165}" y2="{legend_y}" '
            'stroke="#2563eb" stroke-width="2"/>',
            f'<text x="{x + width - 160}" y="{legend_y + 4}" '
            'font-family="sans-serif" font-size="11">observed</text>',
            f'<line x1="{x + width - 95}" y1="{legend_y}" '
            f'x2="{x + width - 70}" y2="{legend_y}" '
            'stroke="#dc2626" stroke-width="2" stroke-dasharray="7 5"/>',
            f'<text x="{x + width - 65}" y="{legend_y + 4}" '
            'font-family="sans-serif" font-size="11">theory</text>',
        )
    )


def write_svg(results: list[dict[str, float | int]]) -> None:
    width = 1120
    height = 780
    panel_width = 530
    panel_height = 350
    panels = (
        (
            25,
            55,
            "Chaining: successful, nodes compared",
            "chaining_success_observed",
            "chaining_success_theoretical",
        ),
        (
            565,
            55,
            "Chaining: unsuccessful, nodes compared",
            "chaining_failure_observed",
            "chaining_failure_theoretical",
        ),
        (
            25,
            415,
            "Linear probing: successful, slots checked",
            "linear_success_observed",
            "linear_success_theoretical",
        ),
        (
            565,
            415,
            "Linear probing: unsuccessful, slots checked",
            "linear_failure_observed",
            "linear_failure_theoretical",
        ),
    )
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{width / 2}" y="30" text-anchor="middle" '
        'font-family="sans-serif" font-size="20">'
        "Hash table lookup cost by load factor</text>",
    ]
    for x, y, title, observed, theoretical in panels:
        _draw_panel(
            parts,
            results,
            x,
            y,
            panel_width,
            panel_height,
            title,
            observed,
            theoretical,
        )
    parts.append("</svg>")
    SVG_PATH.write_text("\n".join(parts) + "\n", encoding="utf-8")


def print_table(results: list[dict[str, float | int]]) -> None:
    print(
        "target α | items | actual α | chain success | chain failure | "
        "linear success | linear failure"
    )
    for row in results:
        print(
            f"{row['target_load_factor']:8.1f} | {row['item_count']:5d} | "
            f"{row['actual_load_factor']:8.4f} | "
            f"{row['chaining_success_observed']:5.2f}/"
            f"{row['chaining_success_theoretical']:5.2f} | "
            f"{row['chaining_failure_observed']:5.2f}/"
            f"{row['chaining_failure_theoretical']:5.2f} | "
            f"{row['linear_success_observed']:5.2f}/"
            f"{row['linear_success_theoretical']:5.2f} | "
            f"{row['linear_failure_observed']:6.2f}/"
            f"{row['linear_failure_theoretical']:6.2f}"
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
