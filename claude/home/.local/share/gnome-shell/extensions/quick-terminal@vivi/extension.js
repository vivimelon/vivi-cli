// Top-bar button + slide animation for kitty's built-in quick access terminal.
// Also puts a split-off kitty window beside the one it came from (kitty's tab_bar.py asks).
// Also keeps the pictures you copy, for the picture tray in Claude's prompt box.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const WM_CLASS = 'kitty-quick-access';
// Kitty's drop-down needs X11 on GNOME.
const KITTEN = ['env', 'KITTY_DISABLE_WAYLAND=1', `${GLib.get_home_dir()}/.local/bin/kitten`, 'quick-access-terminal', '--detach'];
const SLIDE_MS = 220;
const COPIED = `${GLib.get_home_dir()}/.cache/picture-tray/copied`;
const IMAGE_TYPES = {'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp'};
const KEEP_COPIED = 40;
const IFACE = `<node><interface name="local.vivi.QuickTerminal">
  <method name="Toggle"/>
  <method name="SplitNext"><arg type="b" direction="in"/></method>
  <method name="Status"><arg type="s" direction="out"/></method>
</interface></node>`;

export default class QuickTerminal extends Extension {
    enable() {
        this._sliding = false;
        this._button = new PanelMenu.Button(0.5, 'Quick Terminal', true);
        this._button.add_child(new St.Icon({
            icon_name: 'utilities-terminal-symbolic',
            style_class: 'system-status-icon',
        }));
        this._button.accessible_name = 'Quick Terminal';
        this._button.connect('button-press-event', () => {
            this.Toggle();
            return Clutter.EVENT_STOP;
        });
        this._button.connect('touch-event', (_a, event) => {
            if (event.type() === Clutter.EventType.TOUCH_BEGIN)
                this.Toggle();
            return Clutter.EVENT_STOP;
        });
        Main.panel.addToStatusArea(this.uuid, this._button, 1, 'left');

        // Runs after the shell's own handler, replacing its pop-up animation.
        this._mapId = global.window_manager.connect_after('map', (_wm, actor) => {
            if (actor.meta_window?.get_wm_class() === WM_CLASS)
                this._slideDown(actor);
        });

        this._selection = global.display.get_selection();
        this._ownerId = this._selection.connect('owner-changed', (_s, type) => {
            if (type === Meta.SelectionType.SELECTION_CLIPBOARD)
                this._keepPicture();
        });

        this._pairs = new Map(); // window -> [its other half, signal id]
        this._createdId = global.display.connect('window-created', (_d, win) => this._pairUp(win));

        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, this);
        this._dbus.export(Gio.DBus.session, '/local/vivi/QuickTerminal');
    }

    disable() {
        global.window_manager.disconnect(this._mapId);
        this._mapId = null;
        global.display.disconnect(this._createdId);
        for (const [win, [, id]] of this._pairs)
            win.disconnect(id);
        this._pairs = null;
        this._waiting = null;
        this._selection.disconnect(this._ownerId);
        this._selection = null;
        const actor = this._find();
        if (actor) {
            actor.remove_all_transitions();
            actor.translation_y = 0;
        }
        this._dbus.unexport();
        this._dbus = null;
        this._button.destroy();
        this._button = null;
    }

    // Only pictures are ever read or saved, never copied text.
    _keepPicture() {
        const clipboard = St.Clipboard.get_default();
        const mime = Object.keys(IMAGE_TYPES).find(m =>
            clipboard.get_mimetypes(St.ClipboardType.CLIPBOARD).includes(m));
        if (!mime)
            return;
        clipboard.get_content(St.ClipboardType.CLIPBOARD, mime, (_c, bytes) => {
            if (!bytes?.get_size())
                return;
            const sum = GLib.compute_checksum_for_bytes(GLib.ChecksumType.SHA256, bytes).slice(0, 24);
            if (GLib.file_test(`${COPIED}/${sum}.dup`, GLib.FileTest.EXISTS))
                return;
            GLib.mkdir_with_parents(COPIED, 0o700);
            Gio.File.new_for_path(`${COPIED}/${sum}.${IMAGE_TYPES[mime]}`).replace_contents_bytes_async(
                bytes, null, false, Gio.FileCreateFlags.PRIVATE, null, (file, res) => {
                    try {
                        file.replace_contents_finish(res);
                        this._trimPictures();
                    } catch (e) {
                        console.warn(`Quick Terminal: ${e.message}`);
                    }
                });
        });
    }

    _trimPictures() {
        const files = [];
        const list = Gio.File.new_for_path(COPIED).enumerate_children(
            'standard::name,time::modified', Gio.FileQueryInfoFlags.NONE, null);
        for (let i = list.next_file(null); i; i = list.next_file(null)) {
            if (!i.get_name().endsWith('.dup'))
                files.push([i.get_attribute_uint64('time::modified'), list.get_child(i)]);
        }
        list.close(null);
        files.sort((a, b) => b[0] - a[0]).slice(KEEP_COPIED).forEach(([, f]) => f.delete(null));
    }

    _find() {
        return global.get_window_actors().find(a =>
            !a.is_destroyed() && a.meta_window?.get_wm_class() === WM_CLASS) ?? null;
    }

    _runKitten() {
        try {
            Gio.Subprocess.new(KITTEN, Gio.SubprocessFlags.NONE);
        } catch (e) {
            Main.notifyError('Quick Terminal', e.message);
        }
    }

    _slideDown(actor) {
        actor.remove_all_transitions();
        actor.set_scale(1, 1);
        actor.opacity = 255;
        actor.translation_y = -actor.height;
        actor.ease({
            translation_y: 0,
            duration: SLIDE_MS,
            mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
        });
        actor.meta_window.activate(global.get_current_time());
    }

    Toggle() {
        if (this._sliding)
            return;
        const actor = this._find();
        if (!actor) {
            this._runKitten();
            return;
        }
        this._sliding = true;
        actor.ease({
            translation_y: -actor.height,
            duration: SLIDE_MS,
            mode: Clutter.AnimationMode.EASE_IN_CUBIC,
            onStopped: () => {
                this._sliding = false;
                if (this._dbus)
                    this._runKitten();
            },
        });
    }

    // The next kitty window to open goes beside (or below) the one in use now.
    SplitNext(down) {
        const from = global.display.focus_window;
        this._waiting = from && from.get_wm_class() === 'kitty'
            ? {from, down, until: GLib.get_monotonic_time() + 3000000} : null;
    }

    _pairUp(win) {
        if (!this._waiting || win.get_window_type() !== Meta.WindowType.NORMAL)
            return;
        const actor = win.get_compositor_private();
        const id = actor?.connect('first-frame', () => {
            actor.disconnect(id);
            const w = this._waiting;
            if (!w || win.get_wm_class() !== 'kitty')
                return;
            this._waiting = null;
            if (GLib.get_monotonic_time() > w.until || !w.from.get_compositor_private())
                return;
            this._placePair(w.from, win, w.down);
        });
    }

    _placePair(from, win, down) {
        const area = from.get_work_area_current_monitor();
        const wasMaximized = from.is_maximized();
        for (const w of [from, win]) {
            if (w.is_maximized())
                w.unmaximize();
        }
        const half = down ? Math.floor(area.height / 2) : Math.floor(area.width / 2);
        const place = () => {
            if (down) {
                from.move_resize_frame(false, area.x, area.y, area.width, half);
                win.move_resize_frame(false, area.x, area.y + half, area.width, area.height - half);
            } else {
                from.move_resize_frame(false, area.x, area.y, half, area.height);
                win.move_resize_frame(false, area.x + half, area.y, area.width - half, area.height);
            }
        };
        place();
        // Closing one half gives the other its full size back.
        for (const [a, b] of [[from, win], [win, from]]) {
            this._unpair(a);
            this._pairs.set(a, [b, a.connect('unmanaged', () => {
                this._unpair(a);
                if (this._pairs.get(b)?.[0] !== a)
                    return;
                this._unpair(b);
                if (wasMaximized)
                    b.maximize();
            })]);
        }
    }

    _unpair(win) {
        const pair = this._pairs.get(win);
        if (pair) {
            win.disconnect(pair[1]);
            this._pairs.delete(win);
        }
    }

    Status() {
        const a = this._find();
        return a ? `shown y=${a.y} slide=${Math.round(a.translation_y)} size=${a.width}x${a.height} focus=${a.meta_window.has_focus()}` : 'hidden';
    }
}
