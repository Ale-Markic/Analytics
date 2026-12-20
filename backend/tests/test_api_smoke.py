from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.enums import MatchSource, MatchStatus, SegmentStatus, TeamSide
from app.db.models import Match, Team, VideoSegment
from app.db.session import Base, create_db_engine, get_db
from app.main import create_app


def test_api_end_to_end_smoke_with_mock_import_and_validation(tmp_path: Path) -> None:
    db_file = tmp_path / "test_handball.db"
    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    # Seed a match + 2 teams + 1 segment directly
    db = TestingSessionLocal()
    match = Match(
        title="Test Handball Cup",
        source=MatchSource.UPLOAD.value,
        duration_seconds=1800.0,
        status=MatchStatus.READY.value,
    )
    db.add(match)
    db.flush()
    db.add_all(
        [
            Team(match_id=match.id, name="Club A", jersey_color="Azul", side=TeamSide.HOME.value),
            Team(match_id=match.id, name="Club B", jersey_color="Blanco", side=TeamSide.AWAY.value),
        ]
    )
    seg = VideoSegment(
        match_id=match.id,
        segment_number=1,
        label="1.er Tiempo",
        start_offset_seconds=0.0,
        end_offset_seconds=900.0,
        file_path=str(tmp_path / "segment_01.mp4"),
        status=SegmentStatus.PENDING_ANALYSIS.value,
    )
    db.add(seg)
    db.commit()
    match_id, seg_id = match.id, seg.id
    db.close()

    with TestClient(app) as client:
        # Health
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["status"] == "ok"

        # Prompt
        r_prompt = client.get(f"/api/segments/{seg_id}/prompt")
        assert r_prompt.status_code == 200
        assert "Club A" in r_prompt.json()["prompt"]

        # Import Mock JSON directly
        r_import = client.post(f"/api/segments/{seg_id}/import-mock")
        assert r_import.status_code == 200
        imp_data = r_import.json()
        assert imp_data["imported_count"] == 12
        assert imp_data["low_confidence_count"] == 4

        # Dashboard Analytics
        r_dash = client.get(f"/api/analytics/matches/{match_id}/dashboard")
        assert r_dash.status_code == 200
        dash = r_dash.json()
        assert dash["summary"]["total_events"] == 12
        assert len(dash["goalkeeper_heatmap"]["cells"]) == 9
        assert len(dash["play_frequency"]["ranking"]) > 0

        # Validation queue (low confidence filter)
        r_low = client.get(f"/api/events?match_id={match_id}&only_low_confidence=true")
        assert r_low.status_code == 200
        low_events = r_low.json()
        assert len(low_events) == 4

        # 1-click validation PATCH
        ev_id = low_events[0]["id"]
        r_patch = client.patch(
            f"/api/events/{ev_id}",
            json={"goal_zone": 3, "outcome": "gol", "confidence": "high", "verified_by_human": True},
        )
        assert r_patch.status_code == 200
        patched = r_patch.json()
        assert patched["goal_zone"] == 3
        assert patched["outcome"] == "gol"
        assert patched["verified_by_human"] is True

        # Low-confidence count reduced to 3
        r_low_after = client.get(f"/api/events?match_id={match_id}&only_low_confidence=true")
        assert len(r_low_after.json()) == 3
