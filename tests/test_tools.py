from pathlib import Path

from skilltest.tools import list_files


workspace = Path(".")

files = list_files(workspace)

print("Files in workspace:")
for file in files:
    print("-", file)