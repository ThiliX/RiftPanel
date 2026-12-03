"""Compile every GLSL shader into the .qsb file Qt loads. Run after editing a shader."""

import subprocess
from pathlib import Path

SHADERS = Path(__file__).resolve().parents[1] / "src/riftpanel/desktop/shaders"

for source in sorted(SHADERS.glob("*.frag")):
    target = source.with_name(source.name + ".qsb")
    subprocess.run(["pyside6-qsb", "--qt6", "-o", str(target), str(source)], check=True)
    print("built", target.name)
