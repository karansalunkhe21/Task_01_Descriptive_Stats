#!/usr/bin/env python3
"""Descriptive statistics using Pandas."""

import argparse
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Any, Optional

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "output"
REPORT_FILE = OUTPUT_DIR / "pandas_results.txt"

MISSING_TOKENS = ["", "na", "n/a", "null", "none", "nan", "missing", "-", "--"]
TYPE_MATCH_THRESHOLD = 0.90


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compute descriptive statistics using Pandas."
    )
    parser.add_argument(
        "--file",
        type=Path,
        default=None,
        help="Optional path to the CSV file.",
    )
    return parser.parse_args()


def find_csv_file(data_dir: Path) -> Path:
    if not data_dir.exists():
        raise FileNotFoundError(f"Data folder not found: {data_dir}")

    csv_files = sorted(data_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV file found in: {data_dir}")

    if len(csv_files) > 1:
        print("WARNING: Multiple CSV files found:")
        for csv_file in csv_files:
            print(f"  - {csv_file.name}")
        print(f"Using: {csv_files[0].name}\n")

    return csv_files[0]


def resolve_input_file(file_argument: Optional[Path]) -> Path:
    if file_argument is None:
        return find_csv_file(DATA_DIR)

    file_path = file_argument
    if not file_path.is_absolute():
        file_path = PROJECT_DIR / file_path

    if not file_path.exists():
        raise FileNotFoundError(f"CSV file not found: {file_path}")

    if file_path.suffix.lower() != ".csv":
        raise ValueError(f"Expected a CSV file: {file_path.name}")

    return file_path


def load_dataset(file_path: Path) -> tuple[pd.DataFrame, str]:
    """Load the CSV as strings so type inference remains explicit."""
    last_error: Optional[Exception] = None

    for encoding in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            dataframe = pd.read_csv(
                file_path,
                dtype=str,
                encoding=encoding,
                keep_default_na=True,
                na_values=MISSING_TOKENS,
            )
            dataframe.columns = [str(column).strip() for column in dataframe.columns]
            return dataframe, encoding
        except UnicodeDecodeError as error:
            last_error = error

    raise ValueError(f"Unable to decode the CSV file: {last_error}")


def clean_numeric_series(series: pd.Series) -> pd.Series:
    """Convert currency, commas, percentages, and parentheses to numbers."""
    cleaned = series.astype("string").str.strip()
    parenthesized = (
        cleaned.str.startswith("(", na=False)
        & cleaned.str.endswith(")", na=False)
    )

    cleaned = cleaned.str.replace(r"[\$\€\£\¥,\%\s]", "", regex=True)
    cleaned = cleaned.str.replace(r"^\((.*)\)$", r"\1", regex=True)
    cleaned = cleaned.where(~parenthesized, "-" + cleaned)

    return pd.to_numeric(cleaned, errors="coerce")


def infer_column_type(series: pd.Series) -> dict[str, Any]:
    non_null = series.dropna().astype("string").str.strip()
    count = len(non_null)

    if count == 0:
        return {"type": "empty", "match_ratio": 0.0}

    numeric_ratio = clean_numeric_series(non_null).notna().mean()
    if numeric_ratio >= TYPE_MATCH_THRESHOLD:
        return {"type": "numeric", "match_ratio": float(numeric_ratio)}

    parsed_dates = pd.to_datetime(non_null, errors="coerce", format="mixed")
    date_ratio = parsed_dates.notna().mean()
    if date_ratio >= TYPE_MATCH_THRESHOLD:
        return {"type": "date", "match_ratio": float(date_ratio)}

    return {"type": "categorical", "match_ratio": 1.0}


def format_number(value: Any) -> str:
    if pd.isna(value):
        return "N/A"
    return f"{float(value):,.4f}"


def display_value(value: Any, max_length: int = 90) -> str:
    if value is None or pd.isna(value):
        return "N/A"

    text = str(value).replace("\n", " ").replace("\r", " ").strip()
    return text if len(text) <= max_length else text[: max_length - 3] + "..."


def print_structure(dataframe: pd.DataFrame, file_path: Path, encoding: str) -> None:
    print("=" * 80)
    print("PANDAS DESCRIPTIVE STATISTICS REPORT")
    print("=" * 80)
    print(f"Dataset:       {file_path.name}")
    print(f"Encoding:      {encoding}")
    print(f"Total rows:    {dataframe.shape[0]:,}")
    print(f"Total columns: {dataframe.shape[1]:,}")

    print("\n" + "=" * 80)
    print("PANDAS DTYPES AFTER INITIAL LOAD")
    print("=" * 80)
    print(dataframe.dtypes.to_string())

    print("\n" + "=" * 80)
    print("DATAFRAME INFO")
    print("=" * 80)
    dataframe.info()


def print_missing_values(dataframe: pd.DataFrame) -> None:
    counts = dataframe.isna().sum()
    percentages = dataframe.isna().mean() * 100

    print("\n" + "=" * 80)
    print("MISSING VALUES")
    print("=" * 80)
    print(f"{'Column':<34}{'Missing':>14}{'Missing %':>16}")
    print("-" * 80)

    for column in dataframe.columns:
        print(
            f"{column[:33]:<34}"
            f"{int(counts[column]):>14,}"
            f"{percentages[column]:>15.2f}%"
        )


def print_inferred_types(type_results: dict[str, dict[str, Any]]) -> None:
    print("\n" + "=" * 80)
    print("INFERRED DATA TYPES")
    print("=" * 80)
    print(f"{'Column':<34}{'Inferred type':<18}{'Match ratio':>16}")
    print("-" * 80)

    for column, result in type_results.items():
        print(
            f"{column[:33]:<34}"
            f"{result['type']:<18}"
            f"{result['match_ratio']:>15.2%}"
        )


def print_describe_outputs(
    dataframe: pd.DataFrame,
    type_results: dict[str, dict[str, Any]],
) -> None:
    converted = dataframe.copy()
    numeric_columns = [
        column for column, result in type_results.items()
        if result["type"] == "numeric"
    ]

    for column in numeric_columns:
        converted[column] = clean_numeric_series(converted[column])

    print("\n" + "=" * 80)
    print("DATAFRAME.DESCRIBE() - NUMERIC COLUMNS")
    print("=" * 80)
    if numeric_columns:
        print(converted[numeric_columns].describe().to_string())
    else:
        print("No numeric columns detected.")

    non_numeric_columns = [
        column for column, result in type_results.items()
        if result["type"] != "numeric"
    ]

    print("\n" + "=" * 80)
    print("DATAFRAME.DESCRIBE() - NON-NUMERIC COLUMNS")
    print("=" * 80)
    if non_numeric_columns:
        print(dataframe[non_numeric_columns].describe(include="all").to_string())
    else:
        print("No non-numeric columns detected.")


def print_numeric_statistics(
    column: str,
    series: pd.Series,
    type_result: dict[str, Any],
) -> None:
    non_null = series.dropna()
    numeric = clean_numeric_series(non_null)
    valid_count = int(numeric.notna().sum())
    invalid_count = int(len(non_null) - valid_count)

    print(f"\nCOLUMN: {column}")
    print("-" * 80)
    print("Inferred type:               Numeric")
    print(f"Numeric parse match:         {type_result['match_ratio']:.2%}")
    print(f"Count (non-null):            {len(non_null):,}")
    print(f"Valid numeric values used:   {valid_count:,}")
    print(f"Invalid values skipped:      {invalid_count:,}")
    print(f"Mean:                        {format_number(numeric.mean())}")
    print(f"Minimum:                     {format_number(numeric.min())}")
    print(f"Maximum:                     {format_number(numeric.max())}")
    print(f"Standard deviation:          {format_number(numeric.std(ddof=1))}")
    print(f"Median:                      {format_number(numeric.median())}")


def print_categorical_statistics(
    column: str,
    series: pd.Series,
    type_result: dict[str, Any],
) -> None:
    non_null = series.dropna().astype("string").str.strip()
    frequencies = non_null.value_counts(dropna=True)

    mode = frequencies.index[0] if not frequencies.empty else None
    mode_frequency = int(frequencies.iloc[0]) if not frequencies.empty else 0

    print(f"\nCOLUMN: {column}")
    print("-" * 80)
    print(f"Inferred type:               {type_result['type'].capitalize()}")
    if type_result["type"] == "date":
        print(f"Date parse match:            {type_result['match_ratio']:.2%}")
    print(f"Count (non-null):            {int(non_null.count()):,}")
    print(f"Number of unique values:     {int(non_null.nunique()):,}")
    print(f"Mode:                        {display_value(mode)}")
    print(f"Mode frequency:              {mode_frequency:,}")
    print("Top 5 values by frequency:")

    if frequencies.empty:
        print("  No non-missing values")
    else:
        for rank, (value, frequency) in enumerate(frequencies.head(5).items(), start=1):
            print(f"  {rank}. {display_value(value)} -> {int(frequency):,}")


def run_analysis(file_path: Path) -> None:
    dataframe, encoding = load_dataset(file_path)
    type_results = {
        column: infer_column_type(dataframe[column])
        for column in dataframe.columns
    }

    print_structure(dataframe, file_path, encoding)
    print_missing_values(dataframe)
    print_inferred_types(type_results)
    print_describe_outputs(dataframe, type_results)

    print("\n" + "=" * 80)
    print("DETAILED COLUMN STATISTICS")
    print("=" * 80)

    for column in dataframe.columns:
        result = type_results[column]
        if result["type"] == "numeric":
            print_numeric_statistics(column, dataframe[column], result)
        else:
            print_categorical_statistics(column, dataframe[column], result)


def main() -> None:
    args = parse_arguments()

    try:
        input_file = resolve_input_file(args.file)
        report_buffer = StringIO()

        with redirect_stdout(report_buffer):
            run_analysis(input_file)

        report = report_buffer.getvalue()
        print(report, end="")

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        REPORT_FILE.write_text(report, encoding="utf-8")
        print(f"\nReport saved to: {REPORT_FILE.relative_to(PROJECT_DIR)}")

    except (FileNotFoundError, ValueError, pd.errors.ParserError) as error:
        print(f"ERROR: {error}")
    except PermissionError as error:
        print(f"ERROR: Permission denied: {error}")
    except Exception as error:
        print(f"ERROR: An unexpected problem occurred.\nDetails: {error}")


if __name__ == "__main__":
    main()