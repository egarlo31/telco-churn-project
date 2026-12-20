"""
Dynamic JPA Entity Generator Module

This module queries PostgreSQL system metadata (`information_schema`) to automatically
generate annotated Java JPA Entity class files for target database tables. It bridges
PostgreSQL schema structures to Spring Boot domain models without manual intervention.
"""

import os
import re
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

# -----------------------------------------------------------------------------
# 1. Environment & Path Configurations
# -----------------------------------------------------------------------------
# Resolve the project root dynamically (3 levels up) to maintain environment portability
ROOT = Path(__file__).resolve().parents[2]

# Target directory where generated .java JPA Entity files will be written
ENTITY_DIR = ROOT / "springboot" / "src" / "main" / "java" / "com" / "telcochurn" / "app" / "entity"

load_dotenv(ROOT / ".env")
password = os.environ.get("POSTGRES_PASSWORD")
if password is None:
    raise RuntimeError("POSTGRES_PASSWORD not found in .env file")

db_connection = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", "5433")),
    "dbname": os.environ.get("DB_NAME", "telco_churn"),
    "user": os.environ.get("DB_USERNAME", "telco_app"),
    "password": password,
}

# Tables designated for automated JPA Entity code generation
TABLES = [
    "customers",
    "prediction_requests",
    "predictions"
]

# Structural type mapping dictionary (PostgreSQL data types -> Java objects)
POSTGRES_TO_JAVA = {
    "character varying": "String",
    "smallint": "Short",
    "integer": "Integer",
    "bigint": "Long",
    "numeric": "BigDecimal",
    "timestamp without time zone": "LocalDateTime",
    "timestamp with time zone": "Instant",
    "boolean": "Boolean"
}

# Configures JPA @Column attributes according to data type constraints
JPA_COLUMN_PARAMS = {
    "is_nullable": {"jpa": "nullable", "types": "all"},
    "character_maximum_length": {"jpa": "length", "types": ["character varying"]},
    "numeric_precision": {"jpa": "precision", "types": ["numeric"]},
    "numeric_scale": {"jpa": "scale", "types": ["numeric"]}
}

# Explicit Java package imports required for specific target data types
JAVA_IMPORTS = {
    "BigDecimal": "import java.math.BigDecimal;",
    "LocalDateTime": "import java.time.LocalDateTime;",
    "Instant": "import java.time.Instant;"
}

# -----------------------------------------------------------------------------
# 2. Database Metadata Extraction Functions
# -----------------------------------------------------------------------------
def get_table_schema(table_name: str):
    """
    Fetches comprehensive relational metadata for a given table from PostgreSQL.

    Queries information_schema to extract column attributes, primary key constraints,
    and foreign key definitions required to construct accurate JPA mappings.

    Args:
        table_name (str): The name of the database table to inspect.

    Returns:
        dict: Containing table name, columns metadata, primary keys, and foreign keys.
    """
    with psycopg.connect(**db_connection) as connection:
        print("Connected successfully")
        # Use dict_row factory to access record fields by key name rather than index
        with connection.cursor(row_factory=dict_row) as cursor:

            # 1. Validate table existence before attempting metadata extraction
            cursor.execute("""
                SELECT EXISTS (
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = 'public'
                AND table_name = %s);
                """, (table_name,))
            table_exists = cursor.fetchone()["exists"]

            if not table_exists:
                raise RuntimeError(f"Required table '{table_name}' does not exist.")

            # 2. Read structural metadata for all table columns ordered by positional layout
            cursor.execute("""
                SELECT
                    column_name,
                    data_type,
                    is_nullable,
                    character_maximum_length,
                    numeric_precision,
                    numeric_scale,
                    is_identity
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = %s
                ORDER BY ordinal_position;
                """, (table_name,))
            columns_info = cursor.fetchall()

            # 3. Read primary key constraints to inject JPA @Id annotations
            cursor.execute("""
                SELECT
                    kcu.column_name
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu
                    ON tc.constraint_name = kcu.constraint_name
                    AND tc.table_schema = kcu.table_schema
                WHERE tc.constraint_type = 'PRIMARY KEY'
                  AND tc.table_schema = 'public'
                  AND tc.table_name = %s
                ORDER BY kcu.ordinal_position;
            """, (table_name,))

            primary_keys = cursor.fetchall()

            # 4. Read foreign key definitions to support relational mappings
            cursor.execute("""
                SELECT
                    kcu.column_name AS local_column,
                    ccu.table_name AS referenced_table,
                    ccu.column_name AS referenced_column
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu
                    ON tc.constraint_name = kcu.constraint_name
                    AND tc.table_schema = kcu.table_schema
                JOIN information_schema.constraint_column_usage ccu
                    ON tc.constraint_name = ccu.constraint_name
                    AND tc.table_schema = ccu.table_schema
                WHERE tc.constraint_type = 'FOREIGN KEY'
                  AND tc.table_schema = 'public'
                  AND tc.table_name = %s;
            """, (table_name,))

            foreign_keys = cursor.fetchall()

            return {
                "table_name": table_name,
                "columns": columns_info,
                "primary_keys": primary_keys,
                "foreign_keys": foreign_keys,
            }

# -----------------------------------------------------------------------------
# 3. String & Type Converter Helpers
# -----------------------------------------------------------------------------
def snake_to_camel(name: str) -> str:
    """Converts a snake_case database identifier into a camelCase Java property identifier."""
    return re.sub(r"_([a-zA-Z])", lambda match: match.group(1).upper(), name)

def get_java_type(column: dict) -> str:
    """Translates a PostgreSQL column data_type string to its Java wrapper object counterpart."""
    data_type = column["data_type"]

    if data_type not in POSTGRES_TO_JAVA:
        raise ValueError(
            f"Unsupported PostgreSQL type: {data_type}"
        )

    return POSTGRES_TO_JAVA[data_type]

def table_to_entity_name(table_name: str) -> str:
    """Converts a plural snake_case database table name into a singular PascalCase JPA Entity name."""
    singular_name = table_name.removesuffix("s")
    return "".join(word.capitalize() for word in singular_name.split("_"))

# -----------------------------------------------------------------------------
# 4. Entity Code Generator Engine
# -----------------------------------------------------------------------------
def generate_jpa_entity(table_name: str) -> str:
    """
    Synthesizes complete Java JPA Entity class source code from database table schema.

    Dynamically populates package declarations, required imports, class annotations,
    field variables, @Id keys, @GeneratedValue identity specifications, and @Column parameters.

    Args:
        table_name (str): Target table name to model.

    Returns:
        str: Formatted Java source code string.
    """
    schema_metadata = get_table_schema(table_name)
    entity_name = table_to_entity_name(table_name)
    imports = {"import jakarta.persistence.*;"}

    primary_keys = {pk["column_name"] for pk in schema_metadata["primary_keys"]}

    fields = []

    for column in schema_metadata["columns"]:
        sql_name = column["column_name"]
        java_name = snake_to_camel(sql_name)
        java_type = get_java_type(column)

        # Accumulate imports for non-standard types (e.g., BigDecimal, LocalDateTime)
        if java_type in JAVA_IMPORTS:
            imports.add(JAVA_IMPORTS[java_type])

        field_lines = []

        # Annotate primary key members
        if sql_name in primary_keys:
            field_lines.append("    @Id")

        # Annotate auto-incrementing / SERIAL primary keys
        if column["is_identity"] == "YES":
            field_lines.append("    @GeneratedValue(strategy = GenerationType.IDENTITY)")

        jpa_params = [f'name = "{sql_name}"']

        # Construct parameter list for the @Column annotation conditionally
        for metadata_key, config in JPA_COLUMN_PARAMS.items():
            value = column[metadata_key]
            allowed_types = config["types"]

            # Omit parameters where metadata is not specified in DB
            if value is None:
                continue

            # Ensure parameters apply only to matching types (e.g. length only for varchar)
            if allowed_types != "all" and column["data_type"] not in allowed_types:
                continue

            # Translate SQL boolean representation to Java literal
            if metadata_key == "is_nullable":
                value = str(value == "YES").lower()

            jpa_params.append(f'{config["jpa"]} = {value}')

        field_lines.append(f'    @Column({", ".join(jpa_params)})')
        field_lines.append(f"    private {java_type} {java_name};")

        fields.append("\n".join(field_lines))

    fields_code = "\n\n".join(fields)
    imports_code = "\n".join(sorted(imports))

    # Assemble class definition template
    entity_code = f"""package com.telcochurn.app.entity;

{imports_code}

@Entity
@Table(name = "{schema_metadata["table_name"]}")
public class {entity_name} {{

{fields_code}

}}
"""

    return entity_code

# -----------------------------------------------------------------------------
# 5. File I/O Operation
# -----------------------------------------------------------------------------
def write_jpa_entity(table_name: str):
    """
    Generates and persists the Java Entity file to disk.

    Performs idempotency checks by comparing target file content with freshly
    generated code to prevent unnecessary disk writes when no schema changes occur.
    """
    entity_code = generate_jpa_entity(table_name)
    entity_name = table_to_entity_name(table_name)
    file_path = ENTITY_DIR / f"{entity_name}.java"

    ENTITY_DIR.mkdir(parents=True, exist_ok=True)

    # Avoid updating the physical file if structural code remains identical
    if file_path.exists():
        current_code = file_path.read_text(encoding="utf-8")

        if current_code == entity_code:
            print(f"No changes: {file_path}")
            return

    file_path.write_text(entity_code, encoding="utf-8")
    print(f"Generated/updated: {file_path}")

# -----------------------------------------------------------------------------
# 6. Pipeline Execution
# -----------------------------------------------------------------------------
for table_name in TABLES:
    write_jpa_entity(table_name)