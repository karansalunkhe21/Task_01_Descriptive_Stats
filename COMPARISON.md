# Comparison of Pandas and Pure Python Results

## Do the results agree?

Yes, the main results agree. Both scripts found the same dataset size, with 246,745 rows and 40 columns. They also agreed on the important missing-value counts: `ad_delivery_stop_time` has 2,159 missing values, `bylines` has 1,009 missing values, and `estimated_audience_size` has 579 missing values. The numeric columns also matched after rounding. For example, `illuminating_msg_type_cta` has a mean of 0.5728 in both outputs, `illuminating_msg_type_advocacy` has a mean of 0.5486, and `illuminating_incivility` has a mean of 0.1875.

The agreement happened because I made the pure Python script follow the same rules as the Pandas script. Both scripts loaded the CSV values as strings first, used the same missing-value tokens, inferred numeric/date columns only when at least 90% of non-missing values parsed correctly, and used sample standard deviation with `n - 1`, which matches Pandas' default `Series.std()` behavior.

The differences were minor and mostly came from implementation details rather than actual disagreement about the data. Some top-five categorical values with the same frequency appear in a different order because Pandas `value_counts()` and Python's `Counter` do not always break ties the same way. Pandas also made some operations easier to apply consistently across a whole column, while the pure Python script required explicit trimming, parsing, and counting logic. Another small difference is that Pandas' raw `describe(include="all")` can count untrimmed string variants separately, while the detailed reports trim values before counting, which is why cleaned categorical counts are more comparable than the raw Pandas `describe()` table.

## Decisions the pure Python version forced me to make

The pure Python version made several silent Pandas behaviors visible. I had to decide what counts as missing, including blank strings, `na`, `n/a`, `null`, `none`, `nan`, `missing`, `-`, and `--`. I also had to decide how to infer column types instead of relying on Pandas' built-in dtype handling. Since the file contains IDs, dates, dictionary-like strings, list-like strings, and binary indicator columns, I chose a 90% parse-success rule for numeric and date columns.

I also had to write the numeric cleaning rules myself. That meant deciding how to handle commas, currency symbols, percentages, spaces, and parenthesized negative values. For dates, I had to choose which date formats to support. For statistics, I had to explicitly compute the mean, median, minimum, maximum, and sample standard deviation, including the `n - 1` denominator. Pandas normally hides most of those decisions behind methods such as `read_csv()`, `to_numeric()`, `to_datetime()`, `isna()`, `value_counts()`, and `describe()`.

## What I learned from the pure Python version

Writing the pure Python version made the structure of the data much clearer. The columns that look financial or numeric at first, such as `spend`, `impressions`, and `estimated_audience_size`, are not simple numbers. They are range-like strings such as `{'lower_bound': '0', 'upper_bound': '99'}` or `{'lower_bound': '0', 'upper_bound': '999'}`. If I had only used Pandas, I might have accepted the object dtype without thinking carefully about what those values actually represent.

The pure Python version also made the binary indicator columns easier to understand. Many `illuminating_...` columns are 0/1 flags, so their means can be interpreted as proportions. For example, about 57.28% of ads have `illuminating_msg_type_cta` marked, about 54.86% have `illuminating_msg_type_advocacy`, about 38.16% have `illuminating_msg_type_issue`, and about 18.75% have `illuminating_incivility`. Most topic columns are much lower, such as technology and privacy at about 0.12%, military at about 0.22%, and LGBTQ issues at about 0.32%.

The categorical counts also showed concentration in the dataset. `Kamala Harris` is the most common page name with 55,503 ads, followed by `Donald J. Trump` with 23,988 and `Joe Biden` with 14,822. The most common currency is overwhelmingly USD, with 246,599 of 246,745 rows. The most common publisher platform combination is `['facebook', 'instagram']`, appearing 214,434 times. Seeing those counts emerge from manual loops made the dataset feel less like a table of columns and more like a collection of specific records with repeated patterns, missing fields, encoded ranges, and binary annotations.
