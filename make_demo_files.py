"""Write Maya's demo data to data/demo/ and the six templates to templates/."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fairflow.model import COLUMNS, make_demo

root = Path(__file__).resolve().parents[1]
demo = make_demo()
for name, cols in COLUMNS.items():
    demo[name][cols].to_csv(root / "data/demo" / f"{name}.csv", index=False)
    demo[name][cols].head(3).to_csv(root / "templates" / f"{name}.csv", index=False)
print("done")
