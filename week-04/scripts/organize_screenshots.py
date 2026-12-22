"""Select, copy, rename and validate Week 4 screenshot evidence."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from PIL import Image

SOURCE = Path(r"C:\Users\Asus\OneDrive\Desktop\Screenshots")

WEEK = Path(__file__).resolve().parents[1]
DESTINATION = WEEK / "screenshots"

SCREENSHOTS = {
    "003948": "W4_01_executive_overview",
    "003955": "W4_02_revenue_trend_and_confidence_bounds",
    "004003": "W4_03_regional_product_analysis",
    "004008": "W4_04_product_details_tooltip",
    "004015": "W4_05_arima_revenue_forecast",
    "004022": "W4_06_statistical_insights",
    "005520": "W4_07_rls_global_data_restriction",
}

EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
}


def file_hash(path: Path) -> str:
    """Calculate an image file fingerprint."""

    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_screenshot(timestamp: str) -> Path:
    """Locate a reviewed screenshot by its original timestamp."""

    prefix = f"Screenshot 2026-12-23 {timestamp}"

    candidates = [
        path
        for path in SOURCE.iterdir()
        if path.is_file()
        and path.name.lower().startswith(prefix.lower())
        and path.suffix.lower() in EXTENSIONS
    ]

    if not candidates:
        raise FileNotFoundError(f"Screenshot not found: {prefix}")

    candidates.sort(
        key=lambda path: (
            path.stem != prefix,
            len(path.name),
            path.name,
        )
    )

    return candidates[0]


def main() -> None:
    """Copy and validate the selected screenshots."""

    print("=" * 75)
    print("WEEK 4 SCREENSHOT ORGANIZATION")
    print("=" * 75)

    if not SOURCE.is_dir():
        raise FileNotFoundError(SOURCE)

    DESTINATION.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Locate every required screenshot before copying.
    selected = {timestamp: find_screenshot(timestamp) for timestamp in SCREENSHOTS}

    records = []

    for timestamp, name in SCREENSHOTS.items():
        original = selected[timestamp]

        destination = DESTINATION / f"{name}{original.suffix.lower()}"

        with Image.open(original) as image:
            width, height = image.size
            image.verify()

        if destination.exists():
            if file_hash(original) != file_hash(destination):
                raise RuntimeError(
                    f"Different destination file already exists: {destination.name}"
                )

            print(f"[SKIP] Already verified: {destination.name}")

        else:
            shutil.copy2(
                original,
                destination,
            )

            print(f"[PASS] {original.name} -> {destination.name}")

        if file_hash(original) != file_hash(destination):
            raise RuntimeError(f"Copy verification failed: {destination.name}")

        records.append(
            {
                "original_filename": original.name,
                "submission_filename": destination.name,
                "width": width,
                "height": height,
                "file_size": destination.stat().st_size,
                "sha256": file_hash(destination),
                "validation": "PASS",
            }
        )

    report = {
        "selected_screenshots": len(records),
        "validated_screenshots": len(records),
        "original_files_preserved": True,
        "validation": "PASS",
        "files": records,
    }

    report_path = WEEK / "reports" / "screenshot_manifest.json"

    report_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    print("\n" + "=" * 75)
    print("SCREENSHOT ORGANIZATION - PASS")
    print("=" * 75)

    print(f"Source: {SOURCE}")
    print(f"Destination: {DESTINATION}")
    print(f"Validated screenshots: {len(records)}/7")
    print("Original screenshots: PRESERVED")


if __name__ == "__main__":
    main()
