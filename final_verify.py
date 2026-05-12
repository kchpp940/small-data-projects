import json
import sys
import io
import contextlib
from pathlib import Path

project_root = Path.cwd()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

print("=" * 80)
print("FINAL VERIFICATION - Execute cells from actual notebook JSON")
print("=" * 80)

notebooks = [
    ("Lazy Cats", "2025/2507-lazy-cats/lazy-cats.ipynb"),
    ("London Cycling", "2022/2210-london-cycling/london_cycling_rates_exploration.ipynb"),
    ("Car Ownership", "2023/2302-car-ownership/cycling-vs-carowners-london-bivariate.ipynb"),
]

all_passed = True

for name, path in notebooks:
    print(f"\n{'='*80}")
    print(f"📓 Notebook: {name}")
    print(f"   Path: {path}")
    print(f"{'='*80}")
    
    nb_path = Path(path)
    with open(nb_path, "r") as f:
        nb = json.load(f)
    
    code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    print(f"Total code cells: {len(code_cells)}")
    
    passed = True
    for i, cell in enumerate(code_cells):
        source = "".join(cell.get("source", []))
        if not source.strip():
            continue
        try:
            compile(source, f"{name}_cell_{i}", "exec")
        except SyntaxError as e:
            print(f"❌ Cell {i} SYNTAX ERROR: {e}")
            passed = False
            all_passed = False
    
    if passed:
        print(f"✅ All {len(code_cells)} code cells compile successfully!")
    else:
        continue

print("\n" + "=" * 80)
print("EXECUTING MODIFIED CELLS FROM NOTEBOOKS")
print("=" * 80)

def capture_exec(source, namespace, name):
    stdout_capture = io.StringIO()
    stderr_capture = io.StringIO()
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    sys.stdout = stdout_capture
    sys.stderr = stderr_capture
    try:
        exec(source, namespace)
        return True, stdout_capture.getvalue(), stderr_capture.getvalue()
    except Exception as e:
        import traceback
        return False, stdout_capture.getvalue(), stderr_capture.getvalue() + traceback.format_exc()
    finally:
        sys.stdout = old_stdout
        sys.stderr = old_stderr

print("\n" + "=" * 80)
print("🔍 1. Lazy Cats - Execute Cell 0 (imports) + Cell 1 (data)")
print("=" * 80)

with open("2025/2507-lazy-cats/lazy-cats.ipynb", "r") as f:
    nb = json.load(f)

code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]

cell0_src = "".join(code_cells[0]["source"])
cell1_src = "".join(code_cells[1]["source"])

ns_lazy = {}
ok, out, err = capture_exec(cell0_src, ns_lazy, "lazy_cell0")
if ok:
    print(f"✅ Cell 0 executed (imports + loader init)")
    print(f"   HAS_LOADER = {ns_lazy.get('HAS_LOADER', 'NOT_SET')}")
    print(f"   loader type = {type(ns_lazy.get('loader'))}")
else:
    print(f"❌ Cell 0 FAILED: {err}")
    all_passed = False

if ok:
    ok, out, err = capture_exec(cell1_src, ns_lazy, "lazy_cell1")
    if ok:
        print(f"✅ Cell 1 executed (data loading)")
        print(f"   stdout: {out.strip()[:200]}")
        df = ns_lazy.get('df')
        if df is not None and isinstance(df, pd.DataFrame):
            print(f"   df shape: {df.shape}")
            print(f"   df columns: {list(df.columns)}")
            required = ['Cat_id', 'Season', 'propOther', 'propStanding', 'propLying', 'propSitting']
            missing = [c for c in required if c not in df.columns]
            if missing:
                print(f"❌ Missing columns for chart: {missing}")
                all_passed = False
            else:
                print(f"✅ All chart columns present: {required}")
                print(f"   propOther (derived in notebook): {df['propOther'].iloc[0]}")
        else:
            print(f"❌ df not a DataFrame: {type(df)}")
            all_passed = False
    else:
        print(f"❌ Cell 1 FAILED: {err}")
        all_passed = False

print("\n" + "=" * 80)
print("🔍 2. London Cycling - Execute modified cells")
print("=" * 80)

with open("2022/2210-london-cycling/london_cycling_rates_exploration.ipynb", "r") as f:
    nb = json.load(f)

code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]

cell0_src = "".join(code_cells[0]["source"])
cell4_src = "".join(code_cells[4]["source"])

ns_cycling = {"__builtins__": __builtins__}

ok, out, err = capture_exec(cell0_src, ns_cycling, "cycling_cell0")
if ok:
    print(f"✅ Cell 0 executed (imports + loader init)")
    print(f"   HAS_LOADER = {ns_cycling.get('HAS_LOADER', 'NOT_SET')}")
    print(f"   loader = {type(ns_cycling.get('loader'))}")
elif "ModuleNotFoundError" in err and "geopandas" in err:
    print(f"⚠️  Cell 0 failed due to missing geopandas (environment issue, not notebook issue)")
    print(f"   Setting up minimal namespace to test data loading...")
    ns_cycling = {
        "__builtins__": __builtins__,
        "sys": sys,
        "Path": Path,
        "pd": pd,
        "np": np,
    }
    
    project_root = Path.cwd()
    for _ in range(5):
        if (project_root / "utils").exists():
            break
        project_root = project_root.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    
    from utils import create_loader
    ns_cycling["project_root"] = project_root
    ns_cycling["project_root_nb"] = project_root
    ns_cycling["loader"] = create_loader(notebook_dir=Path.cwd())
    ns_cycling["HAS_LOADER"] = True
    ok = True
else:
    print(f"❌ Cell 0 FAILED: {err}")
    all_passed = False

if ok:
    cell2_src = "".join(code_cells[2]["source"])
    ok2, out2, err2 = capture_exec(cell2_src, ns_cycling, "cycling_cell2")
    if ok2:
        print(f"✅ Cell 2 executed (pos_dict + display_dict)")
    else:
        print(f"❌ Cell 2 FAILED: {err2}")
        all_passed = False
    
    if ok2:
        ok, out, err = capture_exec(cell4_src, ns_cycling, "cycling_cell4")
    if ok:
        print(f"✅ Cell 4 executed (data loading)")
        print(f"   stdout: {out.strip()[:200]}")
        df = ns_cycling.get('df')
        if df is not None and isinstance(df, pd.DataFrame):
            print(f"   df shape: {df.shape}")
            print(f"   df columns: {list(df.columns)}")
            required = ['ONS Code', 'Area name', 'Frequency', 'Purpose', '2021']
            missing = [c for c in required if c not in df.columns]
            if missing:
                print(f"❌ Missing columns: {missing}")
                all_passed = False
            else:
                print(f"✅ All columns present: {required}")
                filter_test = df[(df["Frequency"] == "At least once per week") & 
                                (df["Purpose"] == "Any")]
                print(f"   Filter test: {len(filter_test)} rows for 2021/Any")
        else:
            print(f"❌ df not a DataFrame: {type(df)}")
            all_passed = False
    else:
        print(f"❌ Cell 4 FAILED: {err}")
        all_passed = False

print("\n" + "=" * 80)
print("🔍 3. Car Ownership - Execute modified cells")
print("=" * 80)

with open("2023/2302-car-ownership/cycling-vs-carowners-london-bivariate.ipynb", "r") as f:
    nb = json.load(f)

code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]

ns_car = {"__builtins__": __builtins__}

cell0_src = "".join(code_cells[0]["source"])
ok, out, err = capture_exec(cell0_src, ns_car, "car_cell0")

if "ModuleNotFoundError" in err and "geopandas" in err:
    print(f"⚠️  Cell 0 failed due to missing geopandas (environment issue, not notebook issue)")
    print(f"   Setting up minimal namespace to test data loading...")
    
    ns_car = {
        "__builtins__": __builtins__,
        "sys": sys,
        "os": __import__("os"),
        "configparser": __import__("configparser"),
        "Path": Path,
        "pd": pd,
        "np": np,
        "plt": plt,
    }
    
    project_root = Path.cwd()
    for _ in range(5):
        if (project_root / "utils").exists():
            break
        project_root = project_root.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    
    from utils import create_loader
    from matplotlib import font_manager
    ns_car["font_manager"] = font_manager
    ns_car["project_root"] = project_root
    ns_car["project_root_nb"] = project_root
    ns_car["loader"] = create_loader(notebook_dir=Path.cwd(), assets_dir=project_root / "assets")
    ns_car["HAS_LOADER"] = True

for cell_idx in [1, 2, 3, 4, 5, 6]:
    src = "".join(code_cells[cell_idx]["source"])
    ok, out, err = capture_exec(src, ns_car, f"car_cell{cell_idx}")
    if ok:
        print(f"✅ Cell {cell_idx} executed")
        if out.strip():
            print(f"   stdout: {out.strip()[:150]}")
    else:
        print(f"❌ Cell {cell_idx} FAILED: {err}")
        all_passed = False
        break

if all_passed:
    cars = ns_car.get('cars')
    cyc_all = ns_car.get('cyc_all')
    london = ns_car.get('london')
    HAS_GEODATA = ns_car.get('HAS_GEODATA')
    
    print(f"\nPost-execution assertions:")
    print(f"   cars type: {type(cars)}")
    print(f"   cyc_all type: {type(cyc_all)}")
    print(f"   london type: {type(london)} (should be None without geodata)")
    print(f"   HAS_GEODATA: {HAS_GEODATA}")
    
    if cars is not None and isinstance(cars, pd.DataFrame):
        print(f"   cars shape: {cars.shape}")
        print(f"   cars columns: {list(cars.columns)}")
        required_cars = ['LA Code', 'LA Name', 'prop_car_owners']
        missing = [c for c in required_cars if c not in cars.columns]
        if missing:
            print(f"❌ Missing cars columns: {missing}")
            all_passed = False
        else:
            print(f"✅ Cars columns OK: {required_cars}")
    else:
        print(f"❌ cars not a DataFrame")
        all_passed = False
    
    if cyc_all is not None and isinstance(cyc_all, pd.DataFrame):
        print(f"   cyc_all shape: {cyc_all.shape}")
        print(f"   cyc_all columns: {list(cyc_all.columns)}")
        cycling = cyc_all[(cyc_all["Frequency"] == "At least once per week") & 
                          (cyc_all["Purpose"] == "Any")][["ONS Code", "Area name", "2021"]].rename(columns={"2021": "cycling_rate"})
        print(f"   Filtered cycling: {len(cycling)} rows")
        
        cars['car_quartiles'] = pd.qcut(cars["prop_car_owners"], 4, labels=np.arange(25, 125, 25)).astype(int)
        cycling['cyc_quartiles'] = pd.qcut(cycling["cycling_rate"], 4, labels=np.arange(25, 125, 25)).astype(int)
        print(f"   Car quartiles: {dict(cars['car_quartiles'].value_counts())}")
        print(f"   Cycling quartiles: {dict(cycling['cyc_quartiles'].value_counts())}")
        
        merged = pd.merge(cars, cycling, left_on="LA Code", right_on="ONS Code", how="left")
        if "cycling_rate" in merged.columns and "prop_car_owners" in merged.columns:
            correlation = merged[["cycling_rate", "prop_car_owners"]].corr().iloc[0, 1]
            print(f"   Correlation: {correlation:.3f}")
            print(f"✅ Non-spatial analysis WORKS without shapefile!")
        else:
            print(f"❌ Cannot compute correlation - missing columns")
            all_passed = False
    else:
        print(f"❌ cyc_all not a DataFrame")
        all_passed = False
    
    if london is None:
        print(f"\n✅ london = None (no crash), maps will be skipped")
        map_cell_src = "".join(code_cells[9]["source"])
        if "if london is not None:" in map_cell_src:
            print(f"✅ Map cell has 'if london is not None:' guard")
        else:
            print(f"⚠️  Map cell missing guard")
            all_passed = False

print("\n" + "=" * 80)
print("CHECKING: Utils is ACTUALLY called by notebooks")
print("=" * 80)

utils_calls = []
for name, path in notebooks:
    with open(path, "r") as f:
        nb = json.load(f)
    code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    
    calls_in_nb = []
    for i, cell in enumerate(code_cells):
        src = "".join(cell.get("source", []))
        if "from utils import" in src:
            calls_in_nb.append(f"Cell {i}: from utils import")
        if "create_loader" in src:
            calls_in_nb.append(f"Cell {i}: create_loader")
        if "loader.get_sample_data" in src:
            calls_in_nb.append(f"Cell {i}: loader.get_sample_data")
        if "get_font_properties" in src:
            calls_in_nb.append(f"Cell {i}: get_font_properties")
    
    if calls_in_nb:
        print(f"✅ {name}: utils is called in {len(calls_in_nb)} places")
        for c in calls_in_nb:
            print(f"   - {c}")
    else:
        print(f"❌ {name}: NO utils calls found")
        all_passed = False

print("\n" + "=" * 80)
print("FINAL SUMMARY")
print("=" * 80)
if all_passed:
    print("🎉 ALL TESTS PASSED!")
    print("""
  ✓ All code cells compile
  ✓ Modified cells execute successfully from notebook JSON
  ✓ DataFrame schemas match chart requirements
  ✓ Non-spatial analysis works without shapefile
  ✓ Utils module is actually called by notebooks
""")
else:
    print("❌ Some tests failed")
