
import pandas as pd
import duckdb
from pathlib import Path
import hashlib
import re

def calculate_checksum(file_path):
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(4096), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


# Project folder
project_folder = Path(__file__).resolve().parent

# Folders
raw_folder = project_folder / "data"/"raw"
logs_folder = project_folder / "data" / "logs"

logs_folder.mkdir(parents=True, exist_ok=True)

# Database
db_path = project_folder / "data" / "harvestiq.duckdb"
con = duckdb.connect(str(db_path))

load_records = []

# Find all monthly CSV files

csv_files = sorted(raw_folder.glob("*.csv"))

if len(csv_files) != 12:
    raise ValueError(
        f"Expected 12 CSV files, but found {len(csv_files)}"
    )

for file_path in csv_files:

    print("\nLoading:", file_path.name)

    checksum_before = calculate_checksum(file_path)

    df = pd.read_csv(file_path)

    source_rows = len(df)

    # Create a separate raw table for each file
    table_name = "raw_" + re.sub(
        r"[^a-zA-Z0-9_]", "_", file_path.stem
    )

    con.register("temp_df", df)

    con.execute(
    f'CREATE OR REPLACE TABLE "{table_name}" AS SELECT * FROM temp_df'
    ).fetchall()

    con.unregister("temp_df")

    loaded_rows = con.execute(
    f'SELECT COUNT(*) FROM "{table_name}"'
    ).fetchall()[0][0]

    # No rows are set aside during raw ingestion
    set_aside_rows = 0

    difference = source_rows - loaded_rows - set_aside_rows

    checksum_after = calculate_checksum(file_path)

    raw_unchanged = checksum_before == checksum_after

    status = "Loaded to DuckDB raw table"

    if difference != 0 or not raw_unchanged:
        status = "Check required"

    load_records.append({
        "file_name": file_path.name,
        "source_rows": source_rows,
        "loaded_rows": loaded_rows,
        "set_aside_rows": set_aside_rows,
        "difference": difference,
        "status": status,
        "checksum_before": checksum_before,
        "checksum_after": checksum_after,
        "raw_unchanged": raw_unchanged
    })

    print("Source rows:", source_rows)
    print("Loaded rows:", loaded_rows)
    print("Set-aside rows:", set_aside_rows)
    print("Difference:", difference)
    print("Raw file unchanged:", raw_unchanged)


# Save load log
log_df = pd.DataFrame(load_records)

log_path = logs_folder / "load_log.csv"
log_df.to_csv(log_path, index=False)

#Calculate totals
total_source_rows = log_df["source_rows"].sum()
total_loaded_rows = log_df["loaded_rows"].sum()
total_set_aside_rows = log_df["set_aside_rows"].sum()


con.close()

print("\nAll 12 files processed.")
print("Total source rows:", total_source_rows)
print("Total loaded rows:", total_loaded_rows)
print("Total set-aside rows:", total_set_aside_rows)
print("Load log saved at:", log_path)
