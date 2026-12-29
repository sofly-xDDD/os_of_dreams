"use strict";

// Run the actual installed effect with the small part of the KWin API it needs.
const assert = require("node:assert/strict");
const vm = require("node:vm");
const code = require("node:fs").readFileSync(process.argv[2], "utf8");
vm.runInNewContext(code, {}); // no effect host

const events = {};
function signal(name) {
    return {connect: callback => { events[name] = callback; }};
}
const calls = [];
let grabbed = false;
let factor = 1;
const host = {
    effects: {windowAdded: signal("open"), windowClosed: signal("close")},
    effect: {isGrabbed: () => grabbed, readConfig: (_, fallback) => fallback},
    Effect: {WindowAddedGrabRole: 1, WindowClosedGrabRole: 2, Scale: 3, Opacity: 4},
    QEasingCurve: {OutBack: 34, OutCubic: 6, InCubic: 5},
    animationTime: ms => ms * factor,
    animate: options => { calls.push(options); return [10, 11]; },
    cancel: ids => calls.push(ids)
};
vm.runInNewContext(code, host);
const app = {visible: true, normalWindow: true};
events.open({...app, visible: false});
events.open({...app, fullScreen: true});
events.open({...app, canBeAnimatedByToplevelOpenCloseEffect: false});
events.open({visible: true, dock: true});
events.close({...app, skipsCloseAnimation: true});
grabbed = true;
events.open(app);
grabbed = false;
factor = 0;
events.open(app);
factor = 1;
assert.equal(calls.length, 0);

events.open(app);
const [scale, opacity] = calls[0].animations;
assert.equal(scale.type, host.Effect.Scale);
assert.equal(scale.curve, host.QEasingCurve.OutBack);
assert.ok(scale.from < 1 && scale.to === 1);
assert.ok(opacity.from === 0 && opacity.to === 1);
assert.ok(opacity.duration < calls[0].duration);
events.close(app);
assert.deepEqual(calls[1], [10, 11]);
assert.equal(calls[2].animations[1].to, 0);
assert.ok(calls[2].duration < calls[0].duration);
