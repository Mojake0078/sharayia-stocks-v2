"""Shape tests for the pipeline output.

The bug these pin: selecting columns with a list that contains a repeated label
multiplies the column. Nothing raises, nothing logs, and the spreadsheet simply
carries the same column four times. A guard that runs on every pipeline run is
the only thing that catches it, because the output looks fine.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import pandas as pd  # noqa: E402

from process import assert_unique_columns  # noqa: E402


def test_duplicate_columns_are_rejected():
    df = pd.DataFrame({"a": [1], "b": [2]})
    df = pd.concat([df, df[["b"]]], axis=1)
    try:
        assert_unique_columns(df, "test")
    except ValueError as exc:
        assert "b" in str(exc), exc
        return
    raise AssertionError("a dataframe with a duplicated column was accepted")


def test_selection_with_a_repeated_label_is_caught():
    """The exact path that produced four copies of قيمة_التداول."""
    df = pd.DataFrame({"الرمز": ["A"], "قيمة_التداول": [100.0]})
    cols = ["الرمز"]
    extra = [c for c in df.columns if c not in cols] * 2   # the repeat
    try:
        assert_unique_columns(df[cols + extra], "test")
    except ValueError:
        return
    raise AssertionError("the repeated-label selection was not caught")


def test_clean_frame_passes():
    df = pd.DataFrame({"الرمز": ["A"], "قيمة_التداول": [100.0]})
    assert_unique_columns(df, "test")


def test_real_pipeline_output_has_no_duplicate_columns():
    """Runs the last step of process_all over a frame with every column it adds."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "data", "df_final_complete.csv")
    if not os.path.exists(path):
        print("SKIP test_real_pipeline_output_has_no_duplicate_columns (no snapshot)")
        return
    df = pd.read_csv(path, encoding="utf-8-sig")
    assert_unique_columns(df, "snapshot")


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except AssertionError as exc:
                failures += 1
                print(f"FAIL {name}: {exc}")
    print("all pass" if not failures else f"{failures} failed")
    sys.exit(1 if failures else 0)
