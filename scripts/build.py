"""Synchronize the bundled pipe and package the Blender add-on."""
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "sculta_building"
PIPE = ROOT / "pipe"

shutil.copy2(PIPE / "building-block.sculta", ADDON / "building-block.sculta")
shutil.copy2(PIPE / "generate-perimeter.py", ADDON / "perimeter.py")
dist = ROOT / "dist"
dist.mkdir(exist_ok=True)
files = ("__init__.py", "bake.py", "compile_jobs.mjs", "perimeter.py",
         "building-block.sculta", "facade.py", "facade-agnostic.sculta", "facade-shutters.sculta", "facade-stonework.sculta", "facade-orders.sculta", "facade-balconies.sculta", "facade-corners.sculta", "README.md")
with zipfile.ZipFile(dist / "sculta-building-addon.zip", "w", zipfile.ZIP_DEFLATED) as archive:
    for name in files:
        archive.write(ADDON / name, f"sculta_building/{name}")
print(dist / "sculta-building-addon.zip")
