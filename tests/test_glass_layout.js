"use strict";
const vm = require("node:vm");
const fs = require("node:fs");
const assert = require("node:assert/strict");
const code = fs.readFileSync("packages/ood-desktop/glass-layout.js", "utf8");
let created = 0, widgets = [], configs = [];
function Panel() {
    created++;
    this.addWidget = function(id) {
        widgets.push(id);
        return {writeConfig(key, value) {configs.push([id, key, value]);}};
    };
}
const existing = {panels: () => [1], Panel, gridUnit: 18};
vm.runInNewContext(code, existing);
assert.equal(created, 0, "Never reset an existing panel");
let wallpaper = false;
vm.runInNewContext(code, {panels: () => [], desktops: () => [{writeConfig(key, value) {
    wallpaper = key === "Image" && value.endsWith("Dreams-01.png");
}}], Panel, gridUnit: 18});
assert.equal(created, 1);
assert.ok(wallpaper);
for (const applet of ["kickoff", "pager", "icontasks", "systemtray", "digitalclock", "showdesktop"])
    assert.ok(widgets.includes("org.kde.plasma." + applet));
assert.equal(configs.find(c => c[1] === "launchers")[2].length, 4);
