"""
Initialize database schema for RAG system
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
    """Initialize pgvector schema"""
    # Load environment
    from dotenv import load_dotenv
    load_dotenv(root / ".env")

    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        print("❌ DATABASE_URL not found in .env")
        sys.exit(1)

    schema_file = Path(__file__).parent / "schema.sql"
    if not schema_file.exists():
        print(f"❌ Schema file not found: {schema_file}")
        sys.exit(1)

    print(f"📂 Reading schema from: {schema_file}")
    schema_sql = schema_file.read_text()

    print(f"🔗 Connecting to: {db_url.split('@')[1]}")  # Hide password

    try:
        with psycopg.connect(db_url) as conn:
            with conn.cursor() as cur:
                # Execute schema
                cur.execute(schema_sql)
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

    except Exception as e:
        print(f"❌ Database error: {e}")
        sys.exit(1)

    print("🎉 Database schema initialized successfully!")


if __name__ == "__main__":
    init_database()