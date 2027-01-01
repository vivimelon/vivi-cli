// Hands for ~/.local/bin/fixit: Grab() copies the selection, or the whole text box if
// nothing is selected; Put() pastes the fixed text and gives you your clipboard back.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const IFACE = `<node><interface name="local.vivi.FixIt">
  <method name="Grab"><arg type="s" direction="out" name="problem"/><arg type="s" direction="out" name="text"/></method>
  <method name="Put"><arg type="s" direction="in" name="text"/><arg type="b" direction="out" name="pasted"/></method>
  <method name="Cancel"/>
</interface></node>`;
// Ctrl+C stops programs in terminals; in code editors it copies the line instead.
const NOT_HERE = /kitty|terminal|ptyxis|console|konsole|alacritty|foot|wezterm|ghostty|xterm|^code|codium|cursor|jetbrains|zed/i;
const CLIP = St.ClipboardType.CLIPBOARD;
const HELD = Clutter.ModifierType.SHIFT_MASK | Clutter.ModifierType.CONTROL_MASK | Clutter.ModifierType.MOD1_MASK |
    Clutter.ModifierType.MOD4_MASK | Clutter.ModifierType.SUPER_MASK;

export default class FixIt extends Extension {
    enable() {
        this._timers = new Set();
        const seat = (global.stage.context?.get_backend?.() ?? Clutter.get_default_backend()).get_default_seat();
        this._keys = seat.create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
        this._clipboard = St.Clipboard.get_default();
        this._selection = global.display.get_selection();
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, this);
        this._dbus.export(Gio.DBus.session, '/local/vivi/FixIt');
    }

    disable() {
        this._dbus.unexport();
        for (const id of this._timers)
            GLib.source_remove(id);
        this._timers = this._dbus = this._keys = this._clipboard = this._selection = this._window = this._saved = null;
    }

    _wait(ms) {
        return new Promise(done => {
            const id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
                this._timers?.delete(id);
                done();
                return GLib.SOURCE_REMOVE;
            });
            this._timers.add(id);
        });
    }

    _ctrl(key) {
        const t = () => GLib.get_monotonic_time();
        const {PRESSED, RELEASED} = Clutter.KeyState;
        this._keys.notify_keyval(t(), Clutter.KEY_Control_L, PRESSED);
        this._keys.notify_keyval(t(), key, PRESSED);
        this._keys.notify_keyval(t(), key, RELEASED);
        this._keys.notify_keyval(t(), Clutter.KEY_Control_L, RELEASED);
    }

    // Press Ctrl+C and wait for the app to answer; null means nothing was selected.
    async _copy(ms) {
        let changed = false;
        const id = this._selection.connect('owner-changed', (_s, type) => {
            changed ||= type === Meta.SelectionType.SELECTION_CLIPBOARD;
        });
        this._ctrl(Clutter.KEY_c);
        for (let i = 0; i < ms / 20 && !changed; i++)
            await this._wait(20);
        this._selection.disconnect(id);
        return changed ? await this._text() : null;
    }

    _text() {
        return new Promise(done => this._clipboard.get_text(CLIP, (_c, text) => done(text ?? '')));
    }

    async _save() {
        const types = this._clipboard.get_mimetypes(CLIP);
        const image = types.find(t => t.startsWith('image/'));
        if (!types.some(t => t.startsWith('text/')) && image) {
            const bytes = await new Promise(done => this._clipboard.get_content(CLIP, image, (_c, b) => done(b)));
            return {image, bytes};
        }
        return {text: await this._text()};
    }

    _restore() {
        const old = this._saved;
        this._saved = null;
        if (old?.bytes)
            this._clipboard.set_content(CLIP, old.image, old.bytes);
        else if (old?.text)
            this._clipboard.set_text(CLIP, old.text);
    }

    async _grab() {
        const win = global.display.focus_window;
        if (!win || Main.overview.visible)
            return ['Click in a text box first.', ''];
        if (NOT_HERE.test(win.get_wm_class() ?? ''))
            return ["The fix-it key doesn't work in terminals or code editors.", ''];
        if (Main.inputMethod?.content_purpose === Clutter.InputContentPurpose.PASSWORD)
            return ["That's a password box, so I left it alone.", ''];
        // Super is still held down right after the shortcut
        for (let i = 0; i < 100 && global.get_pointer()[2] & HELD; i++)
            await this._wait(20);
        if (global.get_pointer()[2] & HELD)
            return ['Let go of the keys and try again.', ''];
        this._saved = await this._save();
        let text = await this._copy(200);
        if (!text?.trim()) {
            this._ctrl(Clutter.KEY_a);
            await this._wait(60);
            text = await this._copy(500);
        }
        this._window = win;
        if (!text?.trim()) {
            this._restore();
            return ['No text found here.', ''];
        }
        return ['', text];
    }

    async GrabAsync(_args, call) {
        let out;
        if (this._busy) {
            out = ['Still fixing the last one.', ''];
        } else {
            this._busy = true;
            try {
                out = await this._grab();
            } catch (e) {
                logError(e, 'fix-it');
                out = ['Something went wrong while copying.', ''];
            }
            this._busy = false;
        }
        call.return_value(new GLib.Variant('(ss)', out));
    }

    async PutAsync([text], call) {
        const same = global.display.focus_window === this._window;
        this._clipboard.set_text(CLIP, text);
        if (same) {
            await this._wait(30);
            this._ctrl(Clutter.KEY_v);
        }
        call.return_value(new GLib.Variant('(b)', [same]));
        if (same) {
            await this._wait(1200); // slow apps read the clipboard late
            this._restore();
        }
        this._window = null;
    }

    Cancel() {
        this._restore();
        this._window = null;
    }
}
