// Two screens of different sizes only touch along part of their shared edge. On the
// rest of it GNOME stops the mouse dead. Here, pushing against that dead part moves
// the mouse to the nearest point on the other screen. GNOME's own guards in the top
// corners of the main screen (system menu, Activities) still win there.
import Meta from 'gi://Meta';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const PUSH = 25; // how far to push before crossing, so edge buttons stay easy to hit
const INSET = 40; // land this far in: clear of the top bar, where GNOME blocks the way back
const CORNER = 100; // reach past outer corners, or diagonal pushes slip by the end
const FORGET_MS = 400; // pushes further apart than this don't add up

// Each side: does `b` touch that side of `a`, and which way is still allowed.
const SIDES = [
    {along: 'y', out: 1, touches: (a, b) => a.x + a.width === b.x, allow: 'NEGATIVE_X'},
    {along: 'y', out: -1, touches: (a, b) => b.x + b.width === a.x, allow: 'POSITIVE_X'},
    {along: 'x', out: 1, touches: (a, b) => a.y + a.height === b.y, allow: 'NEGATIVE_Y'},
    {along: 'x', out: -1, touches: (a, b) => b.y + b.height === a.y, allow: 'POSITIVE_Y'},
];

const clamp = (n, low, high) => Math.min(Math.max(n, low), high);

// The dead stretches of `a`'s edge: [from, to] pairs not covered by a neighbour.
function deadStretches(a, neighbours, along, size) {
    const end = a[along] + a[size];
    const gaps = [];
    let at = a[along];
    for (const b of [...neighbours].sort((p, q) => p[along] - q[along])) {
        if (b[along] > at)
            gaps.push([at, Math.min(b[along], end)]);
        at = Math.max(at, b[along] + b[size]);
    }
    if (at < end)
        gaps.push([at, end]);
    return gaps;
}

export default class ScreenEdgeSlide extends Extension {
    enable() {
        this._barriers = [];
        Main.layoutManager.connectObject('monitors-changed', () => this._rebuild(), this);
        this._rebuild();
    }

    disable() {
        Main.layoutManager.disconnectObject(this);
        this._clear();
        this._barriers = null;
    }

    _clear() {
        for (const barrier of this._barriers)
            barrier.destroy();
        this._barriers = [];
    }

    _rebuild() {
        this._clear();
        const screens = Main.layoutManager.monitors;
        for (const a of screens) {
            for (const side of SIDES) {
                const size = side.along === 'y' ? 'height' : 'width';
                const neighbours = screens.filter(b => b !== a && side.touches(a, b) &&
                    b[side.along] < a[side.along] + a[size] && a[side.along] < b[side.along] + b[size]);
                if (!neighbours.length)
                    continue;
                const start = a[side.along], end = start + a[size];
                const outside = at => !screens.some(s => s !== a &&
                    s[side.along] < at + CORNER && at - CORNER < s[side.along] + s[size]);
                for (const [from, to] of deadStretches(a, neighbours, side.along, size)) {
                    this._addBarrier(a, side, size, neighbours,
                        from === start && outside(start) ? Math.max(0, from - CORNER) : from,
                        to === end && outside(end) ? to + CORNER : to);
                }
            }
        }
    }

    _addBarrier(a, side, size, neighbours, from, to) {
        const vertical = side.along === 'y';
        const [across, depth] = vertical ? ['x', 'width'] : ['y', 'height'];
        const edge = side.out > 0 ? a[across] + a[depth] : a[across];
        let pushed = 0, last = 0;
        const onHit = (_barrier, event) => {
            if (event.time - last > FORGET_MS)
                pushed = 0;
            last = event.time;
            pushed += Math.max(0, (vertical ? event.dx : event.dy) * side.out);
            if (pushed < PUSH)
                return;
            pushed = 0;

            const [x, y] = global.get_pointer();
            const here = vertical ? y : x;
            const nearest = b => clamp(here,
                Math.max(b[side.along], a[side.along]) + INSET,
                Math.min(b[side.along] + b[size], a[side.along] + a[size]) - INSET);
            const target = neighbours.reduce((best, b) =>
                Math.abs(nearest(b) - here) < Math.abs(nearest(best) - here) ? b : best);
            // Along the edge to where the screens touch, then straight across.
            const seat = global.stage.context.get_backend().get_default_seat();
            const steps = side.out > 0 ? [edge - 2, edge + 1] : [edge + 1, edge - 2];
            for (const step of steps)
                seat.warp_pointer(...vertical ? [step, nearest(target)] : [nearest(target), step]);
        };

        // Right and bottom edges get a second line one pixel in: diagonal pushes into
        // the very corner miss the outer one, which can't start above or left of 0.
        for (const at of side.out > 0 ? [edge - 1, edge] : [edge]) {
            const barrier = new Meta.Barrier({
                backend: global.backend,
                x1: vertical ? at : from,
                x2: vertical ? at : to,
                y1: vertical ? from : at,
                y2: vertical ? to : at,
                directions: Meta.BarrierDirection[side.allow],
            });
            barrier.connect('hit', onHit);
            this._barriers.push(barrier);
        }
    }
}
