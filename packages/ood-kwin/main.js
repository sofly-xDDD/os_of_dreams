"use strict";

// KWin owns the presentation clock. Animate only the composited window image.
(function () {
    if (typeof effects === "undefined" || typeof effect === "undefined") {
        return;
    }

    function transition(window, opening) {
        if (!opening && window.oodEntrance) {
            cancel(window.oodEntrance);
            delete window.oodEntrance;
        }

        const role = opening ? Effect.WindowAddedGrabRole : Effect.WindowClosedGrabRole;
        const eligible = window.canBeAnimatedByToplevelOpenCloseEffect;
        if (effects.hasActiveFullScreenEffect || !window.visible || window.fullScreen ||
            (!opening && window.skipsCloseAnimation) || effect.isGrabbed(window, role) ||
            !(eligible === undefined ? (window.normalWindow || window.dialog) : eligible)) {
            return;
        }

        const ms = opening ? effect.readConfig("Duration", 270) : effect.readConfig("CloseDuration", 160);
        if (ms <= 0) {
            return;
        }
        const duration = animationTime(ms);
        if (duration <= 0) {
            return;
        }
        const scale = opening ? effect.readConfig("InScale", 0.94) : effect.readConfig("OutScale", 0.97);
        const ids = animate({
            window: window,
            duration: duration,
            animations: [
                {type: Effect.Scale, from: opening ? scale : 1, to: opening ? 1 : scale,
                 curve: opening ? QEasingCurve.OutBack : QEasingCurve.InCubic},
                {type: Effect.Opacity, from: opening ? 0 : 1, to: opening ? 1 : 0,
                 duration: opening ? Math.max(1, Math.round(duration * 0.65)) : duration,
                 curve: opening ? QEasingCurve.OutCubic : QEasingCurve.InCubic}
            ]
        });
        if (opening) {
            window.oodEntrance = ids;
        }
    }

    effects.windowAdded.connect(function (window) { transition(window, true); });
    effects.windowClosed.connect(function (window) { transition(window, false); });
})();
