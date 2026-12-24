"""PostgreSQL schema version 1; no destructive upgrade of existing tables."""
from sqlalchemy import inspect, text

from .models import db, WorkspaceAccessPlanEvent, DictionaryEntry, SteReference, AiOperationPlan, SavedScript, SavedScriptVersion, ExportTemplateLibrary, DocumentTemplateLibrary

SCHEMA_LOCK = 7834205309
SEARCH_INDEX = """
CREATE INDEX IF NOT EXISTS ix_note_search_pg ON note USING gin
(to_tsvector('simple'::regconfig, title || ' ' || content))
"""


def create_schema_on_connection(conn):
    # Only the caller may decide whether an existing schema can be used.
    db.metadata.create_all(conn)
    conn.execute(text(SEARCH_INDEX))


def validate_schema(conn, omit=()):
    inspection = inspect(conn)
    expected = {t.name: {c.name for c in t.columns} for t in db.metadata.sorted_tables if t.name not in omit}
    tables = set(inspection.get_table_names())
    if not set(expected).issubset(tables):
        raise RuntimeError("Incomplete PostgreSQL Notes schema; use the documented migration/recovery procedure.")
    for name, columns in expected.items():
        actual_columns = {c["name"]: c for c in inspection.get_columns(name)}
        actual = set(actual_columns)
        if actual != columns:
            raise RuntimeError(f"PostgreSQL Notes schema mismatch in {name}; explicit migration required.")
        table = db.metadata.tables[name]
        for col in table.columns:
            observed_col = actual_columns[col.name]
            if (observed_col["type"].compile(dialect=conn.dialect) != col.type.compile(dialect=conn.dialect)
                    or observed_col["nullable"] != col.nullable):
                raise RuntimeError(f"PostgreSQL column type/nullability mismatch in {name}.{col.name}.")
        pk = set(inspection.get_pk_constraint(name)["constrained_columns"])
        if pk != {c.name for c in table.primary_key}:
            raise RuntimeError(f"PostgreSQL primary key mismatch in {name}.")
        observed = {(tuple(f["constrained_columns"]), f["referred_table"], tuple(f["referred_columns"]))
                    for f in inspection.get_foreign_keys(name)}
        required = {(tuple(c.name for c in f.columns), f.referred_table.name, tuple(e.column.name for e in f.elements))
                    for f in table.foreign_key_constraints}
        if not required.issubset(observed):
            raise RuntimeError(f"PostgreSQL foreign key mismatch in {name}.")


def initialise_postgres(engine):
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": SCHEMA_LOCK})
        inspection = inspect(conn)
        tables = set(inspection.get_table_names())
        if not tables:
            if inspection.get_view_names() or inspection.get_sequence_names():
                raise RuntimeError("Notes requires a dedicated empty PostgreSQL schema.")
            create_schema_on_connection(conn)
        else:
            # Only these explicitly additive tables may be missing from a valid
            # earlier schema; validate before creating anything.
            additions = [m.__table__ for m in (WorkspaceAccessPlanEvent, DictionaryEntry, SteReference, AiOperationPlan, SavedScript, SavedScriptVersion, ExportTemplateLibrary, DocumentTemplateLibrary) if m.__table__.name not in tables]
            if additions:
                validate_schema(conn, omit=tuple(t.name for t in additions))
                for table in additions:
                    table.create(conn)
            validate_schema(conn)
            conn.execute(text(SEARCH_INDEX))
        validate_schema(conn)

