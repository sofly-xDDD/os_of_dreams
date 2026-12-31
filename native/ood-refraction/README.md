# Native refraction package

Uses [4v3ngR/kwin-effects-glass](https://github.com/4v3ngR/kwin-effects-glass)
at commit `a589608d036b3742b3cbae1632428419ededadb3`, version 1.6.3, GPL.
The ISO ships both the source archive and our packaging recipe in
`/usr/share/doc/ood-refraction/`, without running any remote installation script.
The package depends on the exact KWin package version used to compile it.
KWin must be upgraded together with a rebuilt refraction package, or the
optional package can be removed to return to stock blur.
