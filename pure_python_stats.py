from pathlib import Path



import argparse
import csv
import math
from collections import Counter
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any


PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "output"
DEFAULT_REPORT_FILE = OUTPUT_DIR / "pure_python_results.txt"

# Text values interpreted as missing. All comparisons are case-insensitive.
MISSING_TOKENS = {
    "",
    "na",
    "n/a",
    "null",
    "none",
    "nan",
    "missing",
    "-",
    "--",
}

# A column is classified as numeric or date when at least this proportion of
# its non-missing values can be parsed successfully.
TYPE_MATCH_THRESHOLD = 0.90

DATE_FORMATS = (
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%m/%d/%y",
    "%Y/%m/%d",
    "%d/%m/%Y",
    "%B %d, %Y",
    "%b %d, %Y",
    "%Y-%m-%d %H:%M:%S",
    "%m/%d/%Y %H:%M:%S",
)


def parse_arguments() -> argparse.Namespace:
    """Read an optional CSV file path from the command line."""
    parser = argparse.ArgumentParser(
        description="Compute descriptive statistics using pure Python."
    )
    parser.add_argument(
        "--file",
        type=Path,
        default=None,
        help=(
            "Path to the CSV file. When omitted, the script uses the first "
            "CSV file found in the data folder."
        ),
    )
    return parser.parse_args()


def find_csv_file(data_dir: Path) -> Path:
    """
    Return the first CSV file in the data directory.

    Raises:
        FileNotFoundError: If the data folder or a CSV file does not exist.
    """
    if not data_dir.exists():
        raise FileNotFoundError(
            f"Data folder not found: {data_dir}\n"
            "Create a data folder and place the downloaded CSV file inside it."
        )

    csv_files = sorted(data_dir.glob("*.csv"))

    if not csv_files:
        raise FileNotFoundError(
            f"No CSV file was found in: {data_dir}\n"
            "Place the downloaded dataset in the data folder."
        )

    if len(csv_files) > 1:
        print("WARNING: Multiple CSV files were found:")
        for csv_file in csv_files:
            print(f"  - {csv_file.name}")
        print(f"Using: {csv_files[0].name}\n")

    return csv_files[0]


def resolve_input_file(file_argument: Optional[Path]) -> Path:
    """Resolve either the command-line file path or the default data file."""
    if file_argument is None:
        return find_csv_file(DATA_DIR)

    file_path = file_argument
    if not file_path.is_absolute():
        file_path = PROJECT_DIR / file_path

    if not file_path.exists():
        raise FileNotFoundError(f"CSV file not found: {file_path}")

    if file_path.suffix.lower() != ".csv":
        raise ValueError(f"Expected a CSV file, received: {file_path.name}")

    return file_path


def is_missing(value: Any) -> bool:
    """Return True when a value should be treated as missing."""
    if value is None:
        return True

    return str(value).strip().lower() in MISSING_TOKENS


def read_csv_with_encoding(
    file_path: Path,
    encoding: str,
) -> Tuple[List[Dict[str, str]], List[str]]:
    """Load a CSV file with a specified text encoding."""
    rows: List[Dict[str, str]] = []

    with file_path.open("r", encoding=encoding, newline="") as csv_file:
        reader = csv.DictReader(csv_file)

        if reader.fieldnames is None:
            raise ValueError("The CSV file does not contain a header row.")

        original_columns = reader.fieldnames
        columns = [
            column.strip() if column is not None else ""
            for column in original_columns
        ]

        if any(column == "" for column in columns):
            raise ValueError("One or more CSV columns have an empty header.")

        if len(columns) != len(set(columns)):
            raise ValueError(
                "Duplicate column names were found after trimming whitespace."
            )

        # Normalize the row keys so headers with surrounding spaces are handled.
        for raw_row in reader:
            normalized_row: Dict[str, str] = {}

            for original_column, clean_column in zip(
                original_columns, columns
            ):
                normalized_row[clean_column] = raw_row.get(
                    original_column, ""
                )

            rows.append(normalized_row)

    return rows, columns


def load_dataset(
    file_path: Path,
) -> Tuple[List[Dict[str, str]], List[str], str]:
    """
    Load the dataset, trying common encodings without third-party libraries.
    """
    encodings = ("utf-8-sig", "utf-8", "cp1252")
    last_error: Optional[Exception] = None

    for encoding in encodings:
        try:
            rows, columns = read_csv_with_encoding(file_path, encoding)
            return rows, columns, encoding
        except UnicodeDecodeError as error:
            last_error = error

    raise UnicodeDecodeError(
        "unknown",
        b"",
        0,
        1,
        f"Unable to decode the CSV file. Last error: {last_error}",
    )


def clean_numeric_text(value: Any) -> str:
    """
    Normalize common numeric formatting.

    Examples:
        "$1,234.56" -> "1234.56"
        "(500)"     -> "-500"
        "45%"       -> "45"

    Percentages remain in percentage-point form. For example, 45% becomes 45,
    not 0.45.
    """
    text = str(value).strip()

    is_parenthesized_negative = (
        text.startswith("(") and text.endswith(")")
    )
    if is_parenthesized_negative:
        text = text[1:-1].strip()

    for symbol in ("$", "€", "£", "¥", ",", "%"):
        text = text.replace(symbol, "")

    text = text.replace(" ", "")

    if is_parenthesized_negative:
        text = "-" + text

    return text


def try_parse_number(value: Any) -> Optional[float]:
    """Convert a value to float, returning None when conversion fails."""
    if is_missing(value):
        return None

    cleaned = clean_numeric_text(value)

    try:
        number = float(cleaned)
    except (TypeError, ValueError):
        return None

    # Exclude infinity and NaN from valid numeric observations.
    if not math.isfinite(number):
        return None

    return number


def try_parse_date(value: Any) -> Optional[datetime]:
    """Parse common date formats, returning None when parsing fails."""
    if is_missing(value):
        return None

    text = str(value).strip()

    # Handle ISO date/time strings, including those ending in Z.
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        pass

    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(text, date_format)
        except ValueError:
            continue

    return None


def get_non_missing_values(
    rows: List[Dict[str, str]],
    column: str,
) -> List[str]:
    """Return all non-missing raw values from one column."""
    return [
        str(row.get(column, "")).strip()
        for row in rows
        if not is_missing(row.get(column))
    ]


def infer_column_type(values: List[str]) -> Dict[str, Any]:
    """
    Infer whether a column appears empty, numeric, date, or categorical.

    Numeric and date classifications use TYPE_MATCH_THRESHOLD so that a mostly
    numeric column containing a few malformed strings can still be recognized.
    """
    non_null_count = len(values)

    if non_null_count == 0:
        return {
            "type": "empty",
            "non_null_count": 0,
            "numeric_matches": 0,
            "date_matches": 0,
            "match_ratio": 0.0,
        }

    numeric_matches = sum(
        try_parse_number(value) is not None for value in values
    )
    numeric_ratio = numeric_matches / non_null_count

    if numeric_ratio >= TYPE_MATCH_THRESHOLD:
        return {
            "type": "numeric",
            "non_null_count": non_null_count,
            "numeric_matches": numeric_matches,
            "date_matches": 0,
            "match_ratio": numeric_ratio,
        }

    date_matches = sum(
        try_parse_date(value) is not None for value in values
    )
    date_ratio = date_matches / non_null_count

    if date_ratio >= TYPE_MATCH_THRESHOLD:
        return {
            "type": "date",
            "non_null_count": non_null_count,
            "numeric_matches": numeric_matches,
            "date_matches": date_matches,
            "match_ratio": date_ratio,
        }

    return {
        "type": "categorical",
        "non_null_count": non_null_count,
        "numeric_matches": numeric_matches,
        "date_matches": date_matches,
        "match_ratio": 1.0,
    }


def compute_median(sorted_values: List[float]) -> Optional[float]:
    """Compute the median manually from an already sorted list."""
    count = len(sorted_values)

    if count == 0:
        return None

    midpoint = count // 2

    if count % 2 == 1:
        return sorted_values[midpoint]

    return (
        sorted_values[midpoint - 1] + sorted_values[midpoint]
    ) / 2


def compute_numeric_stats(values: List[str]) -> Dict[str, Any]:
    """
    Compute descriptive statistics manually.

    Sample standard deviation is used (denominator n - 1) so the result can be
    compared directly with pandas Series.std(). For fewer than two valid
    numeric values, standard deviation is reported as unavailable.
    """
    numeric_values: List[float] = []
    invalid_values: List[str] = []

    for value in values:
        parsed_value = try_parse_number(value)

        if parsed_value is None:
            invalid_values.append(value)
        else:
            numeric_values.append(parsed_value)

    numeric_count = len(numeric_values)

    if numeric_count == 0:
        return {
            "non_null_count": len(values),
            "numeric_count": 0,
            "invalid_count": len(invalid_values),
            "mean": None,
            "minimum": None,
            "maximum": None,
            "standard_deviation": None,
            "median": None,
        }

    total = sum(numeric_values)
    mean = total / numeric_count
    minimum = min(numeric_values)
    maximum = max(numeric_values)

    sorted_values = sorted(numeric_values)
    median = compute_median(sorted_values)

    if numeric_count < 2:
        standard_deviation = None
    else:
        squared_difference_sum = sum(
            (value - mean) ** 2 for value in numeric_values
        )
        sample_variance = squared_difference_sum / (numeric_count - 1)
        standard_deviation = math.sqrt(sample_variance)

    return {
        "non_null_count": len(values),
        "numeric_count": numeric_count,
        "invalid_count": len(invalid_values),
        "mean": mean,
        "minimum": minimum,
        "maximum": maximum,
        "standard_deviation": standard_deviation,
        "median": median,
    }


def compute_categorical_stats(values: List[str]) -> Dict[str, Any]:
    """Compute count, uniqueness, mode, and top frequencies."""
    if not values:
        return {
            "count": 0,
            "unique_count": 0,
            "mode": None,
            "mode_frequency": 0,
            "top_five": [],
        }

    frequencies = Counter(values)
    top_five = frequencies.most_common(5)
    mode, mode_frequency = top_five[0]

    return {
        "count": len(values),
        "unique_count": len(frequencies),
        "mode": mode,
        "mode_frequency": mode_frequency,
        "top_five": top_five,
    }


def calculate_missing_counts(
    rows: List[Dict[str, str]],
    columns: List[str],
) -> Dict[str, int]:
    """Count missing values for every dataset column."""
    return {
        column: sum(
            is_missing(row.get(column)) for row in rows
        )
        for column in columns
    }


def format_number(value: Optional[float]) -> str:
    """Format a numeric result for readable terminal output."""
    if value is None:
        return "N/A"

    return f"{value:,.4f}"


def display_value(value: Any, max_length: int = 90) -> str:
    """Make long or multiline categorical values easier to scan."""
    if value is None:
        return "N/A"

    text = str(value).replace("\n", " ").replace("\r", " ").strip()

    if len(text) > max_length:
        return text[: max_length - 3] + "..."

    return text


def print_dataset_overview(
    file_path: Path,
    rows: List[Dict[str, str]],
    columns: List[str],
    encoding: str,
    missing_counts: Dict[str, int],
    type_results: Dict[str, Dict[str, Any]],
) -> None:
    """Print overall dataset information and type inference."""
    total_rows = len(rows)

    print("=" * 80)
    print("PURE PYTHON DESCRIPTIVE STATISTICS REPORT")
    print("=" * 80)
    print(f"Dataset:       {file_path.name}")
    print(f"Encoding:      {encoding}")
    print(f"Total rows:    {total_rows:,}")
    print(f"Total columns: {len(columns):,}")
    print(
        "Type rule:     Numeric/date when at least "
        f"{TYPE_MATCH_THRESHOLD:.0%} of non-missing values parse successfully"
    )
    print("Std. dev.:     Sample standard deviation (n - 1)")

    print("\n" + "=" * 80)
    print("DATASET OVERVIEW BY COLUMN")
    print("=" * 80)
    print(
        f"{'Column':<34}"
        f"{'Inferred type':<16}"
        f"{'Missing':>12}"
        f"{'Missing %':>14}"
    )
    print("-" * 80)

    for column in columns:
        missing_count = missing_counts[column]
        missing_percentage = (
            (missing_count / total_rows) * 100
            if total_rows > 0
            else 0.0
        )
        inferred_type = type_results[column]["type"]

        print(
            f"{column[:33]:<34}"
            f"{inferred_type:<16}"
            f"{missing_count:>12,}"
            f"{missing_percentage:>13.2f}%"
        )


def print_numeric_column_report(
    column: str,
    values: List[str],
    type_result: Dict[str, Any],
) -> None:
    """Print statistics for one numeric column."""
    stats = compute_numeric_stats(values)

    print(f"\nCOLUMN: {column}")
    print("-" * 80)
    print("Inferred type:               Numeric")
    print(
        "Numeric parse match:         "
        f"{type_result['match_ratio']:.2%}"
    )
    print(
        "Count (non-null):            "
        f"{stats['non_null_count']:,}"
    )
    print(
        "Valid numeric values used:   "
        f"{stats['numeric_count']:,}"
    )
    print(
        "Invalid values skipped:      "
        f"{stats['invalid_count']:,}"
    )
    print(
        "Mean:                        "
        f"{format_number(stats['mean'])}"
    )
    print(
        "Minimum:                     "
        f"{format_number(stats['minimum'])}"
    )
    print(
        "Maximum:                     "
        f"{format_number(stats['maximum'])}"
    )
    print(
        "Standard deviation:          "
        f"{format_number(stats['standard_deviation'])}"
    )
    print(
        "Median:                      "
        f"{format_number(stats['median'])}"
    )


def print_categorical_column_report(
    column: str,
    values: List[str],
    inferred_type: str,
    type_result: Dict[str, Any],
) -> None:
    """Print statistics for a categorical, date, or empty column."""
    stats = compute_categorical_stats(values)

    print(f"\nCOLUMN: {column}")
    print("-" * 80)
    print(
        "Inferred type:               "
        f"{inferred_type.capitalize()}"
    )

    if inferred_type == "date":
        print(
            "Date parse match:            "
            f"{type_result['match_ratio']:.2%}"
        )

    print(f"Count (non-null):            {stats['count']:,}")
    print(f"Number of unique values:     {stats['unique_count']:,}")
    print(
        "Mode:                        "
        f"{display_value(stats['mode'])}"
    )
    print(
        "Mode frequency:              "
        f"{stats['mode_frequency']:,}"
    )
    print("Top 5 values by frequency:")

    if not stats["top_five"]:
        print("  No non-missing values")
        return

    for rank, (value, frequency) in enumerate(
        stats["top_five"], start=1
    ):
        print(
            f"  {rank}. {display_value(value)} "
            f"-> {frequency:,}"
        )


def run_analysis(file_path: Path) -> None:
    """Load the CSV, infer types, compute statistics, and print a report."""
    rows, columns, encoding = load_dataset(file_path)

    missing_counts = calculate_missing_counts(rows, columns)

    non_missing_by_column = {
        column: get_non_missing_values(rows, column)
        for column in columns
    }

    type_results = {
        column: infer_column_type(non_missing_by_column[column])
        for column in columns
    }

    print_dataset_overview(
        file_path=file_path,
        rows=rows,
        columns=columns,
        encoding=encoding,
        missing_counts=missing_counts,
        type_results=type_results,
    )

    print("\n" + "=" * 80)
    print("DETAILED COLUMN STATISTICS")
    print("=" * 80)

    for column in columns:
        values = non_missing_by_column[column]
        type_result = type_results[column]
        inferred_type = type_result["type"]

        if inferred_type == "numeric":
            print_numeric_column_report(
                column, values, type_result
            )
        else:
            # The assignment treats every non-numeric column categorically.
            print_categorical_column_report(
                column, values, inferred_type, type_result
            )


def main() -> None:
    """Program entry point."""
    args = parse_arguments()

    try:
        input_file = resolve_input_file(args.file)

        # Capture the same report for both terminal output and a text file.
        report_buffer = StringIO()

        with redirect_stdout(report_buffer):
            run_analysis(input_file)

        report = report_buffer.getvalue()
        print(report, end="")

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        DEFAULT_REPORT_FILE.write_text(report, encoding="utf-8")

        print(
            f"\nReport saved to: "
            f"{DEFAULT_REPORT_FILE.relative_to(PROJECT_DIR)}"
        )

    except (FileNotFoundError, ValueError, csv.Error) as error:
        print(f"ERROR: {error}")
    except PermissionError as error:
        print(f"ERROR: Permission denied: {error}")
    except Exception as error:
        print(
            "ERROR: An unexpected problem occurred.\n"
            f"Details: {error}"
        )


if __name__ == "__main__":
    main()
