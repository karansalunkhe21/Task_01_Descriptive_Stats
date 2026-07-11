# Task_01_Descriptive_Stats

## Project Description

This project compares two ways of producing descriptive statistics for a Facebook political ads dataset:

- `pure_python_stats.py` uses only the Python standard library.
- `pandas_stats.py` performs the equivalent analysis with Pandas.

Both scripts summarize dataset structure, missing values, inferred column types, categorical frequencies, date-like columns, and numeric columns. The goal is not only to produce statistics, but also to compare what Pandas handles automatically with what must be written explicitly in pure Python.

The dataset used for this project is expected at:

```bash
data/facebook_political_ads.csv
```

Both scripts also accept a custom CSV path with `--file`, so the code does not depend on an absolute hardcoded path.

## Setup

Create and activate a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies for the Pandas script:

```bash
pip install -r requirements.txt
```

The pure Python script does not require any third-party packages.

## Run the Analysis

Run the pure Python version:

```bash
python pure_python_stats.py
```

Run the Pandas version:

```bash
python pandas_stats.py
```

To analyze a different CSV file:

```bash
python pure_python_stats.py --file path/to/file.csv
python pandas_stats.py --file path/to/file.csv
```

The scripts write reports to:

- `output/pure_python_results.txt`
- `output/pandas_results.txt`

## Summary of Findings

The dataset contains 246,745 ads and 40 columns. Estimated spending is highly concentrated among a small number of large political organizations. Using the midpoint of each reported spend range, the top three sponsor bylines account for just over half of total estimated spending, even though there are 3,790 unique sponsor bylines.

The timing of ad delivery is also concentrated late in the campaign. Spending rises through summer 2024 and peaks in October 2024, which alone accounts for about one-third of estimated spending. Candidate mentions are dominated by Donald Trump, Kamala Harris, and Joe Biden, while many ads have no direct candidate mention in the coded mention field.

See `FINDINGS.md` for the full written analysis.

## Comparison of the Two Approaches

The Pandas and pure Python scripts produce the same main results because they use the same missing-value rules, type-inference threshold, numeric-cleaning assumptions, and sample standard deviation formula. Minor differences come from implementation details, such as how tied categorical values are ordered.

The pure Python version made the hidden work more visible. It required explicit decisions about missing values, date parsing, numeric parsing, type inference, median calculation, standard deviation, and frequency counting. Pandas made the same workflow much shorter, but it also hid many of those decisions behind convenient methods such as `read_csv()`, `isna()`, `to_numeric()`, `to_datetime()`, `value_counts()`, and `describe()`.

See `COMPARISON.md` for the detailed comparison.

## Repository Contents

- `pure_python_stats.py`: descriptive statistics using only the Python standard library
- `pandas_stats.py`: equivalent descriptive statistics using Pandas
- `inspect_data.py`: helper script for inspecting columns and sample rows
- `FINDINGS.md`: narrative research-style findings
- `COMPARISON.md`: comparison of Pandas and pure Python approaches
- `requirements.txt`: Python dependencies for the Pandas script
- `data/`: input CSV location
- `output/`: generated text reports
- `visualizations/`: optional location for bonus charts or figures

## Reproducibility

To reproduce the current results, clone the repository, place `facebook_political_ads.csv` in the `data/` folder, install the dependencies in `requirements.txt`, and run both scripts from the project root. The scripts resolve paths relative to the repository directory and also support `--file`, so they should work on another machine without editing source code.
