import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv
from pathlib import Path
import os
import re

ROOT = Path(__file__).resolve().parents[2]
ENTITY_DIR = ROOT / "springboot" / "src" / "main" / "java" / "com" / "telcochurn" / "app" / "entity"
load_dotenv(ROOT / ".env")
password = os.environ.get("POSTGRES_PASSWORD")
if password is None:
    raise RuntimeError("POSTGRES_PASSWORD not found in .env file")

TABLES = [
    "customers",
    "prediction_requests",
    "predictions"
]

POSTGRES_TO_JAVA = {
    "character varying": "String",
    "smallint": "Short",
    "integer": "Integer",
    "bigint": "Long",
    "numeric": "BigDecimal",
    "timestamp without time zone": "LocalDateTime",
    "boolean": "Boolean"
}

JPA_COLUMN_PARAMS = {
    "is_nullable": {"jpa": "nullable", "types": "all"},
    "character_maximum_length": {"jpa": "length", "types": ["character varying"]},
    "numeric_precision": {"jpa": "precision", "types": ["numeric"]},
    "numeric_scale": {"jpa": "scale", "types": ["numeric"]}
}

JAVA_IMPORTS = {
    "BigDecimal": "import java.math.BigDecimal;",
    "LocalDateTime": "import java.time.LocalDateTime;"
}

def get_table_schema(table_name: str):
    with psycopg.connect(
        host="localhost",
        port=5433,
        dbname="telco_churn",
        user="telco_app",
        password=password
    ) as connection:
        print("Connected successfully")
        with connection.cursor(row_factory=dict_row) as cursor:

            # 1. Validate table existence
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

            # 2. Read columns metadata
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

            # 3. Read primary keys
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

            # 4. Read foreign keys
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

def snake_to_camel(name: str) -> str:
    return re.sub(r"_([a-zA-Z])", lambda match: match.group(1).upper(), name)

def get_java_type(column: dict) -> str:

    data_type = column["data_type"]

    if data_type not in POSTGRES_TO_JAVA:
        raise ValueError(
            f"Unsupported PostgreSQL type: {data_type}"
        )

    return POSTGRES_TO_JAVA[data_type]

def table_to_entity_name(table_name: str) -> str:
    singular_name = table_name[:-1] if table_name.endswith("s") else table_name
    return "".join(word.capitalize() for word in singular_name.split("_"))

def generate_jpa_entity(table_name: str) -> str:
    schema_metadata = get_table_schema(table_name)
    entity_name = table_to_entity_name(table_name)
    imports = {"import jakarta.persistence.*;"}

    primary_keys = {pk["column_name"] for pk in schema_metadata["primary_keys"]}

    fields = []

    for column in schema_metadata["columns"]:
        sql_name = column["column_name"]
        java_name = snake_to_camel(sql_name)
        java_type = get_java_type(column)

        if java_type in JAVA_IMPORTS:
            imports.add(JAVA_IMPORTS[java_type])

        field_lines = []

        if sql_name in primary_keys:
            field_lines.append("    @Id")

        if column["is_identity"] == "YES":
            field_lines.append("    @GeneratedValue(strategy = GenerationType.IDENTITY)")

        jpa_params = [f'name = "{sql_name}"']

        for metadata_key, config in JPA_COLUMN_PARAMS.items():
            value = column[metadata_key]
            allowed_types = config["types"]

            if value is None:
                continue

            if allowed_types != "all" and column["data_type"] not in allowed_types:
                continue

            if metadata_key == "is_nullable":
                value = str(value == "YES").lower()

            jpa_params.append(f'{config["jpa"]} = {value}')

        field_lines.append(f'    @Column({", ".join(jpa_params)})')
        field_lines.append(f"    private {java_type} {java_name};")

        fields.append("\n".join(field_lines))

    fields_code = "\n\n".join(fields)
    imports_code = "\n".join(sorted(imports))

    entity_code = f"""package com.telcochurn.app.entity;

{imports_code}

@Entity
@Table(name = "{schema_metadata["table_name"]}")
public class {entity_name} {{

{fields_code}

}}
"""

    return entity_code

def write_jpa_entity(table_name: str):
    entity_code = generate_jpa_entity(table_name)
    entity_name = table_to_entity_name(table_name)
    file_path = ENTITY_DIR / f"{entity_name}.java"

    ENTITY_DIR.mkdir(parents=True, exist_ok=True)

    if file_path.exists():
        current_code = file_path.read_text(encoding="utf-8")

        if current_code == entity_code:
            print(f"No changes: {file_path}")
            return

    file_path.write_text(entity_code, encoding="utf-8")
    print(f"Generated/updated: {file_path}")

for table_name in TABLES:
    write_jpa_entity(table_name)