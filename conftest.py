import os
import sys

_ROOT = os.path.dirname(__file__)

# Ensure the project root is on sys.path so `import tools.*` works.
sys.path.insert(0, _ROOT)

# Also expose the tools/ directory so that bare `from ingest_modules.*` imports
# inside tools/ingest_to_neo4j.py resolve correctly when imported by tests.
sys.path.insert(0, os.path.join(_ROOT, "tools"))
