"""
Validate the raw Telco Customer Churn dataset schema, align its column names
with the PostgreSQL `customers` table, apply data transformations, and load records.

The module:
- validates the incoming CSV against the audited schema;
- retrieves the target database column metadata;
- normalizes column names for cross-system comparison and mapping;
- handles data type conversion and missing value imputation for total_charges;
- executes batch database insertion into PostgreSQL.
"""

import os
import re
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv


def normalize_column(column: str) -> str:
    """
    Normalizes a column name by removing all non-alphanumeric characters
    and converting the text to lowercase.

    Args:
        column (str): The original column name string.

    Returns:
        str: The sanitized and lowercase string.
    """
    return re.sub(r'[^a-zA-Z0-9]', '', column).lower()

# -----------------------------------------------------------------------------
# 1. Path Definition & File Loading
# -----------------------------------------------------------------------------
# Resolve the project root directory dynamically (3 levels up from this file)
ROOT = Path(__file__).resolve().parents[2]

# Define input file paths for raw source data and the audit metadata file
DATA_PATH = ROOT / "data" / "raw" / "WA_Fn-UseC_-Telco-Customer-Churn.csv"
DATA_AUDIT = ROOT / "data" / "processed" / "column_audit.csv"

# Load source files into pandas DataFrames
data_raw = pd.read_csv(DATA_PATH)
data_audit = pd.read_csv(DATA_AUDIT)

# -----------------------------------------------------------------------------
# 2. Raw Schema Integrity Checks
# -----------------------------------------------------------------------------
# Ensure loaded DataFrames contain data before processing
assert not data_raw.empty, "Raw dataset is empty."
assert not data_audit.empty, "Data audit is empty."

# Extract target column lists
columns_expected = data_audit["column"].tolist()
columns_raw = data_raw.columns.tolist()

# Validate that incoming raw columns match the expected audit schema contract exactly
assert columns_expected == columns_raw, (
    f"Column mismatch.\n"
    f"Missing: {set(columns_expected) - set(columns_raw)}\n"
    f"Extra: {set(columns_raw) - set(columns_expected)}"
)

print("Dataset loaded successfully.")
print("Starting database load...")

# -----------------------------------------------------------------------------
# 3. Database Metadata Retrieval
# -----------------------------------------------------------------------------
# Load environment variables from .env file
load_dotenv(ROOT / ".env")

# Connection settings are environment-configurable so the same script works
# against Docker Compose (port 5433 on the host) and any other deployment.
db_connection = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", "5433")),
    "dbname": os.environ.get("DB_NAME", "telco_churn"),
    "user": os.environ.get("DB_USERNAME", "telco_app"),
    "password": os.environ["POSTGRES_PASSWORD"],
}

# Establish connection to the local PostgreSQL database instance
with psycopg.connect(**db_connection) as connection, connection.cursor() as cursor:
    # Fetch ordered column metadata for the target table from PostgreSQL system tables
    cursor.execute("""
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'customers'
            ORDER BY ordinal_position;
        """)

    database_columns = [row[0] for row in cursor.fetchall()]

print("Database schema retrieved successfully.")

# -----------------------------------------------------------------------------
# 4. Column Alignment and Comparison
# -----------------------------------------------------------------------------
# Normalize column lists for cross-system validation
database_columns_normalize = [normalize_column(column) for column in database_columns]
columns_raw_normalize = [normalize_column(column) for column in columns_raw]

# Enforce set-equality between raw file headers and database column structures
assert set(columns_raw_normalize) == set(database_columns_normalize), (
    f"Schema mismatch.\n"
    f"Missing in database: "
    f"{set(columns_raw_normalize) - set(database_columns_normalize)}\n"
    f"Extra in database: "
    f"{set(database_columns_normalize) - set(columns_raw_normalize)}"
)

print("Raw and database schemas match successfully.")

# Build lookup dictionary mapping normalized names to target database column names
database_lookup = {
    normalize_column(column): column
    for column in database_columns
}

# Construct direct column mapping dictionary (raw_name -> database_name)
column_map = {}

for raw_column in columns_raw:
    normalized = normalize_column(raw_column)
    column_map[raw_column] = database_lookup[normalized]

# -----------------------------------------------------------------------------
# 5. Data Transformation & Validation
# -----------------------------------------------------------------------------
# Copy raw data and rename columns to align with database schema
data_raw_copy = data_raw.copy()
data_db = data_raw_copy.rename(columns=column_map)

# Reorder columns to match strict database ordinal positioning
data_db = data_db[database_columns]

# Convert total_charges to numeric, coercing non-numeric values (spaces) to NaN
data_db["total_charges"] = pd.to_numeric(
    data_db["total_charges"],
    errors="coerce"
)

# Identify invalid missing values (NaNs in total_charges where tenure is greater than 0)
invalid_total_charges = (
    data_db["total_charges"].isna()
    & (data_db["tenure"] != 0)
)

# Assert that missing total_charges only occur for new customers (tenure == 0)
assert not invalid_total_charges.any(), (
    "Unexpected invalid total_charges values."
)

# Impute missing total_charges with 0 for zero-tenure records
data_db["total_charges"] = data_db["total_charges"].fillna(0)

# -----------------------------------------------------------------------------
# 6. Database Batch Load
# -----------------------------------------------------------------------------
# Convert DataFrame records into a list of tuples for SQL insertion
rows = list(data_db.itertuples(index=False, name=None))

# Dynamically construct parameterized INSERT statement
column_names = ", ".join(database_columns)
placeholders = ", ".join(["%s"] * len(database_columns))

insert_query = f"""
    INSERT INTO customers ({column_names})
    VALUES ({placeholders})
"""

# Re-open database connection to perform batch transaction
with psycopg.connect(**db_connection) as connection:

    with connection.cursor() as cursor:

        # Check that the table is empty before loading the dataset.
        cursor.execute("SELECT COUNT(*) FROM customers;")
        existing_count = cursor.fetchone()[0]

        if existing_count != 0:
            raise RuntimeError(
                f"customers table already contains "
                f"{existing_count} records."
            )

        # Execute batch insertion of all dataset records.
        cursor.executemany(
            insert_query,
            rows
        )

        # Validate the number of rows after insertion.
        cursor.execute("SELECT COUNT(*) FROM customers;")
        inserted_count = cursor.fetchone()[0]

        if inserted_count != len(data_db):
            raise RuntimeError(
                f"Row count mismatch: "
                f"expected {len(data_db)}, "
                f"found {inserted_count}."
            )

    # Commit transaction to make changes permanent.
    connection.commit()

print(
    f"Database load completed successfully: "
    f"{inserted_count} customers inserted."
)

