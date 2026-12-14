const SETTLE_MS = 120;
const RESAMPLE_MS = 950;
const edges = ["top", "right", "bottom", "left"];
const normalize = angle => ((angle % 360) + 360) % 360;
const sideways = angle => angle === 90 || angle === 270;

export function createRaceViewport({ display, frame, safeArea, touch, phone, onAxisChange, onResize }) {
    const view = window.visualViewport;
    let current, pending, request = 0, readUntil = 0;
    let racing = false, lastLandscape = 90, angle = 0, rotation = 0;

    function measure() {
        const layoutWidth = document.documentElement.clientWidth || window.innerWidth;
        const layoutHeight = document.documentElement.clientHeight || window.innerHeight;
        const hasView = view?.width > 0 && view?.height > 0 && Math.abs(view.scale - 1) < .02;
        const width = Math.round(hasView ? view.width : layoutWidth);
        const height = Math.round(hasView ? view.height : layoutHeight);
        if (!width || !height) return null;
        const landscape = width > height;
        const candidates = [window.screen.orientation?.angle, window.orientation]
            .filter(Number.isFinite).map(normalize);
        const reportedAngle = candidates.find(candidate => sideways(candidate) === landscape);
        // WebKit may send a square or dimensions for two different orientations mid-rotation.
        if (phone && (Math.max(width,height) < Math.min(width,height)*1.15 ||
            hasView && landscape !== (layoutWidth > layoutHeight) && reportedAngle === undefined)) return null;
        const screenExtent = Math.max(window.screen.width,window.screen.height);
        if (phone && screenExtent && width > screenExtent + 12) return null;
        const nativeAngle = reportedAngle ?? (landscape ? lastLandscape : 0);
        const safe = getComputedStyle(safeArea);
        return { width, height, landscape, nativeAngle,
            x: Math.round(hasView ? view.pageLeft ?? view.offsetLeft : window.scrollX) || 0,
            y: Math.round(hasView ? view.pageTop ?? view.offsetTop : window.scrollY) || 0,
            insets: edges.map(edge => Number.parseFloat(safe.getPropertyValue("padding-"+edge)) || 0),
        };
    }

    function apply() {
        if (!current) return;
        if (current.landscape) lastLandscape = current.nativeAngle;
        const nextAngle = touch.matches ? lastLandscape : current.nativeAngle;
        const axisChanged = nextAngle !== angle;
        const nextRotation = racing && touch.matches && !current.landscape
            ? (lastLandscape - current.nativeAngle + 540) % 360 - 180 : 0;
        const rotationChanged = nextRotation !== rotation;
        angle = nextAngle;
        rotation = nextRotation;
        for (const edge of ["width", "height", "x", "y"]) {
            display.style.setProperty("--viewport-"+edge, current[edge]+"px");
        }
        display.dataset.viewportReady = "";
        frame.toggleAttribute("data-virtual-landscape", rotation !== 0);
        frame.style.setProperty("--game-view-rotation",rotation+"deg");
        // Keep buttons clear of the notch, whichever physical edge it maps to.
        const shift = rotation > 0 ? 1 : rotation < 0 ? 3 : 0;
        edges.forEach((edge,index) => frame.style.setProperty("--game-safe-"+edge,
            current.insets[(index+shift)%4]+"px"));
        if (axisChanged || rotationChanged) onAxisChange();
    }

    function collect(now) {
        const next = measure();
        const key = next ? JSON.stringify(next) : "";
        if (!next) pending = undefined;
        else if (key !== current?.key) {
            if (key !== pending?.key) pending = {key,since:now};
            if (!current || now - pending.since >= SETTLE_MS) {
                current = {...next,key};
                pending = undefined;
                apply();
                onResize();
            }
        } else pending = undefined;
        request = now < readUntil ? window.requestAnimationFrame(collect) : 0;
    }

    function schedule() {
        readUntil = performance.now()+RESAMPLE_MS;
        if (!request) request = window.requestAnimationFrame(collect);
    }

    window.addEventListener("resize",schedule);
    window.addEventListener("orientationchange",schedule);
    window.addEventListener("pageshow",schedule);
    window.screen.orientation?.addEventListener("change",schedule);
    document.addEventListener("fullscreenchange",schedule);
    document.addEventListener("visibilitychange",() => { if (!document.hidden) schedule(); });
    view?.addEventListener("resize",schedule);
    view?.addEventListener("scroll",schedule);
    collect(performance.now());
    return {
        get angle() { return angle; },
        get rotation() { return rotation; },
        setRacingLayout(enabled) {
            racing = enabled;
            apply();
            schedule();
        },
    };
}
