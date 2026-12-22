// Top-bar button + slide animation for kitty's built-in quick access terminal.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const WM_CLASS = 'kitty-quick-access';
// Kitty's drop-down needs X11 on GNOME.
const KITTEN = ['env', 'KITTY_DISABLE_WAYLAND=1', `${GLib.get_home_dir()}/.local/bin/kitten`, 'quick-access-terminal', '--detach'];
const SLIDE_MS = 220;
const IFACE = `<node><interface name="local.vivi.QuickTerminal">
  <method name="Toggle"/>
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

        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, this);
        this._dbus.export(Gio.DBus.session, '/local/vivi/QuickTerminal');
    }

    disable() {
        global.window_manager.disconnect(this._mapId);
        this._mapId = null;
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

    Status() {
        const a = this._find();
        return a ? `shown y=${a.y} slide=${Math.round(a.translation_y)} size=${a.width}x${a.height} focus=${a.meta_window.has_focus()}` : 'hidden';
    }
}
