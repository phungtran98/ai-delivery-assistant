"""
Initialize database schemas for RAG and weekly reports
Run: python app/rag/init_db.py
"""
import os
import sys
from pathlib import Path
import psycopg

# Add project root to path
root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(root))


def init_database():
    """Initialize the local database for document search and reports."""
    # Load environment
    from dotenv import load_dotenv
    load_dotenv(root / ".env")

    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        print("❌ DATABASE_URL not found in .env")
        sys.exit(1)

    schema_files = [
        Path(__file__).with_name("schema.sql"),
        root / "app" / "reports.sql",
        root / "app" / "auth.sql",
    ]

    try:
        with psycopg.connect(db_url) as conn:
            with conn.cursor() as cur:
                for schema_file in schema_files:
                    print(f"📂 Applying schema from: {schema_file}")
                    cur.execute(schema_file.read_text(encoding="utf-8"))
                conn.commit()

                # Verify table created
                cur.execute("""
                            SELECT table_name
                            FROM information_schema.tables
                            WHERE table_name = 'document_chunks'
                            """)
                result = cur.fetchone()

                if result:
                    print("✅ Table 'document_chunks' created")

                    # Check indexes
                    cur.execute("""
                                SELECT indexname
                                FROM pg_indexes
                                WHERE tablename = 'document_chunks'
                                """)
                    indexes = cur.fetchall()
                    print(f"✅ Created {len(indexes)} indexes:")
                    for idx in indexes:
                        print(f"   - {idx[0]}")
                else:
                    print("⚠️  Table not found after creation")

    except (OSError, psycopg.Error) as e:
        print(f"❌ Database error: {e}")
        sys.exit(1)

    print("🎉 Database schema initialized successfully!")


if __name__ == "__main__":
    init_database()