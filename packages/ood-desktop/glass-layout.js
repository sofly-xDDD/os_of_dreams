// Initial layout only. Never remove an existing panel or modify user files.
(function () {
    if (panels().length !== 0) return;
    for (const desktop of desktops()) {
        desktop.wallpaperPlugin = "org.kde.image";
        desktop.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
        desktop.writeConfig("Image", "file:///usr/share/wallpapers/Dreams-01.png");
    }
    const panel = new Panel();
    panel.location = "bottom";
    panel.height = Math.max(46, Math.round(gridUnit * 2.8));
    panel.lengthMode = "fill";
    panel.alignment = "center";
    panel.hiding = "none";
    panel.floating = true;
    panel.opacity = "adaptive";
    panel.addWidget("org.kde.plasma.panelspacer");
    const start = panel.addWidget("org.kde.plasma.kickoff");
    start.currentConfigGroup = ["General"];
    start.writeConfig("icon", "start-here-kde");
    panel.addWidget("org.kde.plasma.pager");
    const tasks = panel.addWidget("org.kde.plasma.icontasks");
    tasks.currentConfigGroup = ["General"];
    tasks.writeConfig("launchers", [
        "applications:org.kde.dolphin.desktop",
        "applications:firefox.desktop",
        "applications:org.kde.konsole.desktop",
        "applications:systemsettings.desktop"
    ]);
    panel.addWidget("org.kde.plasma.panelspacer");
    panel.addWidget("org.kde.plasma.systemtray");
    panel.addWidget("org.kde.plasma.digitalclock");
    panel.addWidget("org.kde.plasma.showdesktop");
})();
