#!/usr/bin/env python3
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
root=ET.Element("wallpapers")
for i in range(1,8):
    wallpaper=ET.SubElement(root,"wallpaper",deleted="false")
    ET.SubElement(wallpaper,"name").text=f"Dreams {i:02d}"
    ET.SubElement(wallpaper,"filename").text=f"/usr/share/wallpapers/Dreams-{i:02d}.png"
    ET.SubElement(wallpaper,"options").text="zoom"
    ET.SubElement(wallpaper,"shade_type").text="solid"
    ET.SubElement(wallpaper,"pcolor").text="#172031"
    ET.SubElement(wallpaper,"scolor").text="#172031"
ET.ElementTree(root).write(sys.argv[1],encoding="utf-8",xml_declaration=True)
