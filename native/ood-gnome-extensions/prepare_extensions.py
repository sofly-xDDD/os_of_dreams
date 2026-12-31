#!/usr/bin/env python3
"""Materialize exact, reviewed GNOME extensions without running installer scripts."""
import json
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import zipfile

EXTENSIONS = {
    "blur-my-shell-81.zip": ("blur-my-shell@aunetx", 81),
    "dash-to-dock-111.zip": ("dash-to-dock@micxgx.gmail.com", 111),
    "magic-lamp-25.zip": ("compiz-alike-magic-lamp-effect@hermes83.github.com", 25),
}

def patch_magic(path):
    text = path.read_text()
    old = "    enable() {\n        this.settingsData = new SettingsData(this.getSettings());"
    new = """    enable() {
        // OS of Dreams: make repeated enabling idempotent and avoid wrapping
        // window-manager hooks recursively after a GNOME Shell session reload.
        if (this.minimizeId || this.unminimizeId)
            return;
        if (!Main.wm?._shellwm)
            return;
        this.settingsData = new SettingsData(this.getSettings());"""
    if text.count(old) != 1:
        raise RuntimeError("Unexpected upstream Genie code, inspect before patching")
    path.write_text(text.replace(old, new))

def patch_glass(path):
    text = path.read_text()
    old = "'id': <'effect_liquid_glass_refraction'>,\n                                'params': <{\n                                    'tint': <0>\n                                }>"
    new = """'id': <'effect_liquid_glass_refraction'>,
                                'params': <{
                                    'tint': <0.08>,
                                    'strength': <0.84>,
                                    'edge_size': <24.0>,
                                    'falloff': <1.65>,
                                    'refraction_style': <0.8>,
                                    'blur_radius': <3.0>,
                                    'rim_width': <2.4>,
                                    'reach': <8.0>,
                                    'rgb_fringing': <0.07>,
                                    'gloss': <0.85>,
                                    'specular_strength': <0.21>,
                                    'edge_shadow': <0.35>,
                                    'edge_glow': <0.55>
                                }>"""
    if text.count(old)!=1:
        raise RuntimeError("Unexpected upstream Liquid Glass preset")
    path.write_text(text.replace(old,new))

def prepare(src, dest):
    for filename, (uuid, version) in EXTENSIONS.items():
        folder = dest / uuid
        folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(src / filename) as z:
            seen = set()
            for item in z.infolist():
                name = PurePosixPath(item.filename)
                mode = item.external_attr >> 16
                if (name.is_absolute() or ".." in name.parts or "\\" in item.filename
                        or stat.S_ISLNK(mode) or item.filename in seen):
                    raise RuntimeError("Unsafe member in " + filename)
                seen.add(item.filename)
                z.extract(item, folder)
        metadata = json.loads((folder / "metadata.json").read_text())
        if metadata["uuid"] != uuid or metadata["version"] != version or "51" not in metadata["shell-version"]:
            raise RuntimeError("Extension incompatible with GNOME 51")
        if filename.startswith("blur-my-shell"):
            patch_glass(folder / "schemas/org.gnome.shell.extensions.blur-my-shell.gschema.xml")
        if filename.startswith("magic-lamp"):
            patch_magic(folder / "extension.js")
        subprocess.run(["glib-compile-schemas", "--strict", str(folder / "schemas")], check=True)

if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
