import sys
from pathlib import Path

# Add backend/ to Python path
ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from alembic import command
from alembic.config import Config


def main():
    command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")


if __name__ == "__main__":
    main()