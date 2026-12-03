"""Data written at every start. The files under version control are the source:
values changed directly in the database are overwritten.
"""

from contextlib import closing
from pathlib import Path

from app.db.calibration_seed import seed_calibration
from app.db.connection import connect
from app.db.parts_seed import seed_parts
from app.db.repositories import tracks
from app.schemas.track import Track

TRACKS_DIR = Path(__file__).resolve().parents[3] / "shared" / "fixtures" / "tracks"
# Low, medium and high downforce, in the order they are listed.
SEED_TRACKS = ("speedway", "composite", "twisty")


def load_track(slug: str) -> Track:
    path = TRACKS_DIR / f"{slug}.json"
    return Track.model_validate_json(path.read_text(encoding="utf-8"))


def seed(db_path: Path) -> None:
    """Write the calibration values, parts and seed tracks in one transaction."""
    seeds = [load_track(slug) for slug in SEED_TRACKS]
    with closing(connect(db_path)) as conn:
        conn.execute("BEGIN")
        try:
            seed_calibration(conn)
            seed_parts(conn)
            for track in seeds:
                tracks.upsert(conn, track)
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        conn.execute("COMMIT")
