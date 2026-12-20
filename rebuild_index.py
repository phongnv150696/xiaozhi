"""
Rebuild vector index after clearing documents
"""
import os
import sys
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(__file__))

from xiaozhi_lookup_backend import rebuild_vector_index

print("🔄 Rebuilding vector index...")
try:
    rebuild_vector_index()
    print("✅ Vector index rebuilt successfully!")
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
