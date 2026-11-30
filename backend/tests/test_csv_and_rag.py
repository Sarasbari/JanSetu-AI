from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Base, Category, Department
from app.services.csv_loader import P90_TABLE, ingest_all_csvs
from app.services.rag_store import RagStore


def test_csv_ingestion_and_p90(tmp_path: Path) -> None:
    db_path = tmp_path / "test_phase1.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionTest = sessionmaker(bind=engine)

    with SessionTest() as db:
        counts = ingest_all_csvs(db)
        assert counts["departments"] == 20
        assert counts["categories"] == 30
        assert counts["history_records"] == 800
        assert counts["p90_buckets"] > 0
        assert len(P90_TABLE) == counts["p90_buckets"]

        assert db.query(Department).count() == 20
        assert db.query(Category).count() == 30

        c018 = db.get(Category, "C018")
        assert c018 is not None
        assert c018.is_sensitive is True
        assert c018.identity_hiding is True
        assert c018.auto_resolve_allowed is False


def test_rag_store_top5_query(tmp_path: Path) -> None:
    db_path = tmp_path / "test_rag.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionTest = sessionmaker(bind=engine)

    from app.services.csv_loader import HISTORY_RECORDS

    with SessionTest() as db:
        ingest_all_csvs(db)

    rag = RagStore(persist_dir=tmp_path / "chroma_test")
    indexed = rag.index_history_if_empty(HISTORY_RECORDS[:50])
    assert indexed == 50

    matches = rag.query_similar_history("pipeline leakage water supply", top_k=5)
    assert len(matches) == 5
    assert all("history_id" in m and "similarity_score" in m for m in matches)
