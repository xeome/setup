// The arithmetic Shot, Calendar and Walls depend on, and the greeting zen's
// hometab copies, kept out of QML so node can check it:
// node tools/calc.test.mjs

// The crop box in frame pixels for a selection in the screen's logical pixels,
// or null when none of it is on screen. The selection is cut to the screen on
// all four sides first (a window can hang off any edge), then its edges are
// rounded rather than its width: rounding x and width apart can land a pixel
// past the frame, and vips refuses the whole crop for that.
export function crop(sel, w, h, frameW, frameH) {
    const kx = frameW / w, ky = frameH / h;
    const x1 = Math.round(Math.max(0, sel.x) * kx), x2 = Math.round(Math.min(w, sel.x + sel.width) * kx);
    const y1 = Math.round(Math.max(0, sel.y) * ky), y2 = Math.round(Math.min(h, sel.y + sel.height) * ky);
    return x2 > x1 && y2 > y1 ? { x: x1, y: y1, w: x2 - x1, h: y2 - y1 } : null;
}

// ISO 8601 week number of the week holding d (any day of it).
export function isoWeek(d) {
    const thu = new Date(d.getFullYear(), d.getMonth(), d.getDate() + 3 - (d.getDay() + 6) % 7);
    const jan1 = new Date(thu.getFullYear(), 0, 1);
    // Round before dividing: a DST boundary in between leaves the raw
    // millisecond gap an hour short of a whole number of days.
    return Math.floor(Math.round((thu - jan1) / 86400000) / 7) + 1;
}

// The greeting for an hour of the day, 0-23.
export function greeting(h) {
    return h < 5 ? "night" : h < 12 ? "morning" : h < 18 ? "afternoon" : "evening";
}

// The dot-matrix bake of a wallpaper file, as dots.py names it: the last
// extension swapped for -dots.png.
export function dotsName(file) {
    return file.replace(/\.[^.]*$/, "") + "-dots.png";
}

export function isDots(file) {
    return file.endsWith("-dots.png");
}

// Where waypaper's current wallpaper (`~/…` as it writes it) sits in the
// picker's list of originals, and whether it is a bake: from Walls' store, or
// one baked into the repo beside its original. index -1 for anything else.
export function sourceOf(current, files) {
    const name = current.slice(current.lastIndexOf("/") + 1);
    const plain = files.indexOf(name);
    if (plain >= 0)
        return { index: plain, dots: false };
    const baked = files.findIndex(f => dotsName(f) === name);
    return { index: baked, dots: baked >= 0 };
}
