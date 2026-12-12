"""Rebuild the vector index from knowledge_base/.

Usage:
    python -m scripts.build_kb
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import rag_engine  # noqa: E402


def main():
    count = rag_engine.rebuild_index()
    print(f"Indexed {count} chunks into {rag_engine.VECTOR_DB_PATH}")


if __name__ == "__main__":
    main()
