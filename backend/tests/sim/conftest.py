import sys
from pathlib import Path

# The shared helpers live one level up.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
