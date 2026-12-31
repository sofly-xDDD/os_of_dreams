#!/usr/bin/env python3
"""Render original vector application/folder icons (no Apple assets)."""
from pathlib import Path
import sys
# Original retro smartphone iconography: sculpted materials, specular
# highlights and tactile inset details. No OEM artwork or trademark assets.
SVG = {
    "files": ('#ffd985','#b76a0e','<path d="M22 39V30Q22 25 29 25H52L62 35H101Q107 35 107 42V93Q107 100 99 100H29Q22 100 22 93Z" fill="url(#gold)" stroke="#b57a23" stroke-width="1.6"/><path d="M23 51H108L99 97Q98 101 92 101H30Q24 101 23 95Z" fill="url(#amber)" stroke="#c38b36" stroke-width="1.5"/><path d="M29 54H102" stroke="#fff4b1" stroke-width="2" stroke-linecap="round"/>'),
    "settings": ('#aab7bf','#3e4853','<path d="M55 22H73L76 35 84 39 96 34 106 47 97 58 98 68 108 77 101 91 87 90 79 96 76 108H59L55 96 45 93 33 99 23 84 31 73 30 63 20 53 28 39 42 40 51 35Z" fill="url(#metal)" stroke="#596b7c" stroke-width="1.5"/><circle cx="64" cy="65" r="20" fill="url(#dark)" stroke="#e0e8ef" stroke-width="2"/>'),
    "terminal": ('#626d7a','#111827','<rect x="20" y="28" width="88" height="72" rx="12" fill="url(#dark)" stroke="#a9b8c5" stroke-width="1.5"/><path d="M35 32H103V44Q64 37 25 55V43Q25 32 35 32Z" fill="#fff" opacity=".09"/><path d="M36 51 53 66 36 81M64 81H89" stroke="#86edbf" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'),
    "browser": ('#4eacf1','#194783','<circle cx="64" cy="64" r="42" fill="url(#ocean)" stroke="#2470aa" stroke-width="1.5"/><path d="M31 38l13-8 12 5 5 10-12 9 10 8-7 11-13-3-7-13zm41-9 13 3 12 11 4 14-13 6-1 14-15 19-9-6 7-16-9-13 5-12 13-4z" fill="url(#green)"/><path d="M22 74Q64 103 107 53" stroke="#fff4ba" stroke-width="4" fill="none" stroke-linecap="round"/>'),
    "calculator": ('#74848e','#344051','<rect x="29" y="19" width="70" height="90" rx="12" fill="url(#metal)" stroke="#6b7989" stroke-width="1.5"/><rect x="39" y="30" width="50" height="22" rx="5" fill="url(#lcd)"/><g fill="url(#key)"><rect x="39" y="61" width="20" height="16" rx="4"/><rect x="69" y="61" width="20" height="16" rx="4"/><rect x="39" y="85" width="20" height="16" rx="4"/><rect x="69" y="85" width="20" height="16" rx="4" fill="url(#amber)"/></g>'),
    "notes": ('#eec366','#c6861b','<rect x="25" y="22" width="78" height="85" rx="7" fill="url(#paper)" stroke="#bc9b65" stroke-width="1.5"/><path d="M25 35H103V29Q103 22 96 22H32Q25 22 25 29Z" fill="url(#gold)"/><path d="M39 52H88M39 66H88M39 80H74" stroke="#b3a78a" stroke-width="3" stroke-linecap="round"/><path d="M73 94 93 49l8 3-20 45-10 7z" fill="url(#amber)" stroke="#a36a24" stroke-width="1"/>'),
    "photos": ('#85c4ef','#287c9d','<rect x="22" y="27" width="84" height="74" rx="6" fill="url(#paper)" stroke="#a0bbc2" stroke-width="1.5"/><rect x="28" y="33" width="72" height="54" rx="3" fill="url(#sky)"/><circle cx="79" cy="49" r="9" fill="url(#gold)"/><path d="M28 87V73L48 52 66 73 77 62 100 87Z" fill="url(#green)"/>'),
    "calendar": ('#f07a63','#933128','<rect x="24" y="26" width="80" height="83" rx="9" fill="url(#paper)" stroke="#b27265" stroke-width="1.5"/><path d="M24 49H104V35Q104 26 95 26H33Q24 26 24 35Z" fill="url(#red)"/><path d="M43 20V35M85 20V35" stroke="#455461" stroke-width="6" stroke-linecap="round"/><text x="64" y="92" text-anchor="middle" font-family="sans-serif" font-size="38" font-weight="bold" fill="#a94134">31</text>'),
    "clock": ('#8897a5','#344453','<circle cx="64" cy="64" r="43" fill="url(#paper)" stroke="#91a2ae" stroke-width="2"/><path d="M64 32V38M90 64H96M64 90V96M32 64H38" stroke="#687989" stroke-width="3" stroke-linecap="round"/><path d="M64 40v25l17 12" stroke="#374653" stroke-width="5" stroke-linecap="round" fill="none"/><circle cx="64" cy="64" r="4" fill="#c74a3d"/>'),
    "store": ('#82c74e','#317926','<path d="M34 47H94L102 103H26Z" fill="url(#paper)" stroke="#8dac72" stroke-width="1.5"/><path d="M50 47V39Q50 25 64 25T78 39V47" fill="none" stroke="#dce8c8" stroke-width="6" stroke-linecap="round"/><path d="M45 73 58 83 83 60" fill="none" stroke="#54862d" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>'),
    "media": ('#b284e1','#58318d','<rect x="19" y="30" width="90" height="70" rx="12" fill="url(#dark)" stroke="#c6b0ec" stroke-width="1.5"/><circle cx="64" cy="64" r="24" fill="url(#purple)" stroke="#d7bcff" stroke-width="1.5"/><path d="M57 50 78 64 57 78Z" fill="url(#paper)"/>'),
    "camera": ('#b4bbc5','#535d6b','<path d="M33 39 43 26H84L94 39H103Q110 39 110 47V92Q110 101 101 101H27Q18 101 18 92V47Q18 39 27 39Z" fill="url(#metal)" stroke="#81909c" stroke-width="1.5"/><circle cx="64" cy="70" r="24" fill="url(#dark)" stroke="#b7c1ce" stroke-width="2"/><circle cx="64" cy="70" r="17" fill="url(#lens)"/><ellipse cx="59" cy="63" rx="6" ry="3" fill="#ddf9ff" opacity=".65"/>'),
    "bottles": ('#74d3b3','#236c6a','<path d="M48 22H80V32H48Z" fill="url(#metal)"/><path d="M51 32V52L34 70V94Q34 106 46 106H82Q94 106 94 94V70L77 52V32Z" fill="url(#glass)" stroke="#d4ffff" stroke-width="1.5"/><path d="M36 81Q49 70 66 81T92 80V94Q92 103 82 103H46Q36 103 36 94Z" fill="url(#green)"/><path d="M43 76V93" stroke="#fff" stroke-opacity=".65" stroke-width="3" stroke-linecap="round"/>'),
    "trash": ('#b8c8d0','#566d7a','<path d="M34 44H94L87 104H41Z" fill="url(#metal)" stroke="#879ba6" stroke-width="1.5"/><path d="M53 56V91M64 56V92M75 56V91" stroke="#7d929e" stroke-width="3" stroke-linecap="round"/><path d="M32 43H96V34Q96 31 92 31H36Q32 31 32 34Z" fill="url(#steel)"/><path d="M52 31V24H76V31" fill="none" stroke="#c4d2da" stroke-width="5" stroke-linejoin="round"/>'),
    "monitor": ('#4d8c96','#244956','<rect x="19" y="29" width="90" height="70" rx="10" fill="url(#dark)" stroke="#a4bdc4" stroke-width="1.5"/><path d="M28 67h15l8-21 13 34 11-23 8 10h17" fill="none" stroke="#86efaa" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'),
    "install": ('#8cadf4','#3a5ab2','<rect x="28" y="73" width="72" height="30" rx="7" fill="url(#metal)" stroke="#839cc2" stroke-width="1.5"/><circle cx="86" cy="94" r="3" fill="#59c983"/><path d="M53 26H75V54H88L64 78 40 54H53Z" fill="url(#green)" stroke="#91d268" stroke-width="1.5"/>'),
    "dreams": ('#7eb8fb','#5342b1','<path d="M64 18C51 46 38 55 18 64c20 9 33 18 46 46 13-28 26-37 46-46C90 55 77 46 64 18Z" fill="url(#metal)" stroke="#d7eeff" stroke-width="1.5"/><path d="M64 18V64L18 64C38 55 51 46 64 18Z" fill="#e7f7ff" opacity=".45"/><path d="m64 43 15 21-15 21-15-21Z" fill="url(#purple)"/>'),
}
ALIASES = {
    "files": ["org.gnome.Nautilus","system-file-manager","folder","user-home","folder-documents","folder-download","folder-music","folder-pictures","folder-videos"],
    "settings": ["org.gnome.Settings","preferences-system","gnome-control-center"],
    "terminal": ["org.gnome.Console","org.gnome.Terminal","utilities-terminal"],
    "browser": ["firefox","org.gnome.Epiphany","web-browser"],
    "calculator": ["org.gnome.Calculator","accessories-calculator"],
    "notes": ["org.gnome.TextEditor","accessories-text-editor"],
    "photos": ["org.gnome.Loupe","org.gnome.Photos","image-viewer"],
    "calendar": ["org.gnome.Calendar","x-office-calendar"], "clock":["org.gnome.clocks","preferences-system-time"],
    "store": ["org.gnome.Software","system-software-install"], "media": ["org.gnome.Totem","org.gnome.Showtime","multimedia-video-player"],
    "camera":["org.gnome.Snapshot","camera-photo"],"bottles":["com.usebottles.bottles","ood-bottles"],"trash":["user-trash","user-trash-full"],
    "monitor":["org.gnome.SystemMonitor","utilities-system-monitor"], "install":["ood-install-live","drive-harddisk"],
    "dreams":["start-here","os-of-dreams"],
}
def generate(root):
    root.mkdir(parents=True, exist_ok=True)
    (root/"index.theme").write_text("[Icon Theme]\nName=Dreams\nComment=Original OS of Dreams retro 3D enamel icons\nInherits=Adwaita,hicolor\nDirectories=scalable/apps,scalable/places,scalable/status\n\n[scalable/apps]\nSize=128\nType=Scalable\nMinSize=16\nMaxSize=512\nContext=Applications\n\n[scalable/places]\nSize=128\nType=Scalable\nMinSize=16\nMaxSize=512\nContext=Places\n\n[scalable/status]\nSize=128\nType=Scalable\nMinSize=16\nMaxSize=512\nContext=Status\n")
    for kind,(light,dark,mark) in SVG.items():
        art=f'''<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<defs>
<linearGradient x1="0" y1="0" id="body" x2=".22" y2="1"><stop stop-color="{light}"/><stop offset=".58" stop-color="{dark}" stop-opacity=".85"/><stop offset="1" stop-color="{dark}"/></linearGradient>
<linearGradient x1="0" y1="0" id="bevel" x2=".2" y2="1"><stop stop-color="#fff" stop-opacity=".65"/><stop offset=".55" stop-color="#fff" stop-opacity=".1"/><stop offset="1" stop-color="#111820" stop-opacity=".42"/></linearGradient>
<linearGradient x1="0" y1="0" id="gloss" x2="0" y2="1"><stop stop-color="#fff" stop-opacity=".23"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<linearGradient x1="0" y1="0" id="metal" x2="0" y2="1"><stop stop-color="#f8fbff"/><stop offset=".55" stop-color="#c5cfd7"/><stop offset="1" stop-color="#8594a4"/></linearGradient>
<linearGradient x1="0" y1="0" id="steel" x2="0" y2="1"><stop stop-color="#8797a8"/><stop offset=".45" stop-color="#b8c5d0"/><stop offset="1" stop-color="#77899c"/></linearGradient>
<linearGradient x1="0" y1="0" id="dark" x2=".2" y2="1"><stop stop-color="#364759"/><stop offset=".5" stop-color="#131e2c"/><stop offset="1" stop-color="#202e3a"/></linearGradient>
<linearGradient x1="0" y1="0" id="paper" x2="0" y2="1"><stop stop-color="#fffef6"/><stop offset=".7" stop-color="#f6f2de"/><stop offset="1" stop-color="#c5c6b7"/></linearGradient>
<linearGradient x1="0" y1="0" id="gold" x2="0" y2="1"><stop stop-color="#fff6a4"/><stop offset=".4" stop-color="#fdd75a"/><stop offset="1" stop-color="#d38b20"/></linearGradient>
<linearGradient x1="0" y1="0" id="amber" x2="0" y2="1"><stop stop-color="#ffe480"/><stop offset=".28" stop-color="#f6b83c"/><stop offset="1" stop-color="#b86a15"/></linearGradient>
<linearGradient x1="0" y1="0" id="green" x2="0" y2="1"><stop stop-color="#c0f27a"/><stop offset=".42" stop-color="#76b942"/><stop offset="1" stop-color="#357e31"/></linearGradient>
<linearGradient x1="0" y1="0" id="red" x2="0" y2="1"><stop stop-color="#ff9b80"/><stop offset=".43" stop-color="#df5541"/><stop offset="1" stop-color="#8f241d"/></linearGradient>
<linearGradient x1="0" y1="0" id="purple" x2="0" y2="1"><stop stop-color="#cdb3ff"/><stop offset=".45" stop-color="#8c69d8"/><stop offset="1" stop-color="#4f329c"/></linearGradient>
<linearGradient x1="0" y1="0" id="ocean" x2=".4" y2="1"><stop stop-color="#b1edff"/><stop offset=".37" stop-color="#418fc9"/><stop offset="1" stop-color="#13458a"/></linearGradient>
<linearGradient x1="0" y1="0" id="sky" x2="0" y2="1"><stop stop-color="#399be0"/><stop offset="1" stop-color="#ddf3e5"/></linearGradient>
<linearGradient x1="0" y1="0" id="lcd" x2="0" y2="1"><stop stop-color="#8ba87a"/><stop offset=".35" stop-color="#d5edab"/><stop offset="1" stop-color="#9fbd8b"/></linearGradient>
<linearGradient x1="0" y1="0" id="key" x2="0" y2="1"><stop stop-color="#fbfdff"/><stop offset=".5" stop-color="#a7b2be"/><stop offset="1" stop-color="#687481"/></linearGradient>
<linearGradient x1="0" y1="0" id="glass" x2="1" y2=".3"><stop stop-color="#f1ffff" stop-opacity=".92"/><stop offset=".3" stop-color="#86c8bc" stop-opacity=".8"/><stop offset=".7" stop-color="#39998f" stop-opacity=".9"/><stop offset="1" stop-color="#c8fff4" stop-opacity=".8"/></linearGradient>
<radialGradient id="lens" cx=".35" cy=".29" r=".7"><stop stop-color="#b5ebff"/><stop offset=".38" stop-color="#4788ab"/><stop offset=".72" stop-color="#364b7f"/><stop offset="1" stop-color="#12192f"/></radialGradient>
</defs>
<!-- A bevelled enamel tile, with depth and a curved clearcoat reflection. -->
<rect x="8" y="8" width="112" height="114" rx="22" fill="#19222e" opacity=".25"/>
<rect x="7" y="4" width="114" height="114" rx="22" fill="url(#body)" stroke="url(#bevel)" stroke-width="1.7"/>
<path d="M27 10H101Q115 10 115 26V43Q70 62 13 43V26Q13 10 27 10Z" fill="url(#gloss)"/>
<!-- The central object has its own material gradients and a relief shadow. -->
<g transform="translate(0 3)" opacity=".12" fill="#111">{mark}</g>
{mark}
</svg>'''
        for name in ALIASES[kind]:
            context="places" if name.startswith("folder") or name=="user-home" else "status" if name.startswith("user-trash") else "apps"
            target=root/"scalable"/context/(name+".svg")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(art)
if __name__=="__main__":
    generate(Path(sys.argv[1]))
