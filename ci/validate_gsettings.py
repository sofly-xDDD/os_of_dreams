"""Validate each configured key, GVariant value and schema range."""
import argparse
import configparser
from pathlib import Path
from gi.repository import Gio, GLib

p=argparse.ArgumentParser()
p.add_argument("config",type=Path)
p.add_argument("extensions",type=Path)
p.add_argument("--extensions-only",action="store_true")
a=p.parse_args()
sources=[]
base=Gio.SettingsSchemaSource.get_default()
if base: sources.append(base)
for directory in a.extensions.glob("*/schemas"):
    if (directory/"gschemas.compiled").exists():
        sources.append(Gio.SettingsSchemaSource.new_from_directory(str(directory),base,True))
by_path={}
for source in sources:
    for id in source.list_schemas(True)[0]:
        schema=source.lookup(id,True)
        path=schema.get_path()
        if path: by_path[path.strip("/")]=schema
cfg=configparser.ConfigParser(interpolation=None)
cfg.optionxform=str
cfg.read(a.config)
count=0
for section in cfg.sections():
    if a.extensions_only and not section.startswith("org/gnome/shell/extensions/"):
        continue
    schema=by_path.get(section)
    if schema is None:
        raise SystemExit("Unknown GSettings section: "+section)
    for name,value in cfg[section].items():
        if not schema.has_key(name):
            raise SystemExit(f"Unknown GSettings key: {section}/{name}")
        key=schema.get_key(name)
        variant=GLib.Variant.parse(key.get_value_type(),value,None,None)
        if not key.range_check(variant):
            raise SystemExit(f"GSettings out of range: {section}/{name}={value}")
        count+=1
print(f"GSettings audit: {count} configured keys validated against installed schemas")
