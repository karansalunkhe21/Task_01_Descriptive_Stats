import csv
from pathlib import Path

DATA_FILE = Path("data/facebook_political_ads.csv")


def inspect_dataset(file_path: Path) -> None:
    if not file_path.exists():
        print(f"File not found: {file_path}")
        return

    with file_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        if reader.fieldnames is None:
            print("The CSV file does not contain column headers.")
            return

        print("Columns:")
        for index, column in enumerate(reader.fieldnames, start=1):
            print(f"{index}. {column}")

        rows = []
        for index, row in enumerate(reader):
            rows.append(row)

            if index == 4:
                break

        print("\nFirst 5 rows:")
        for row_number, row in enumerate(rows, start=1):
            print(f"\nRow {row_number}")
            for column, value in row.items():
                print(f"  {column}: {value}")


if __name__ == "__main__":
    inspect_dataset(DATA_FILE)