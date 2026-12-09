import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_DIR))

from app.db.workspace import workspace_session
from app.models.ownership import DEMO_ORGANIZATION_ID
from app.services.reconciliation.execution import run_once


def main():
    with workspace_session(DEMO_ORGANIZATION_ID) as db:
        run = run_once(db)

        print("===== RECONCILIATION PERSISTED =====")
        print(f"Run ID:        {run.run_id}")
        print(f"Total records: {run.total_records}")
        print(f"Matched:       {run.matched_records}")
        print(f"Exceptions:    {run.exception_count}")
        print(f"Status:        {run.status}")



if __name__ == "__main__":
    main()