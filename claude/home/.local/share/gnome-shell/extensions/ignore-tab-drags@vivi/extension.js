// While a tab is dragged, kitty floats a preview window with no app name or title.
// Tiling Shell skips windows that can't be resized, so report these as such.
import Meta from 'gi://Meta';
import {Extension, InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class IgnoreTabDrags extends Extension {
    enable() {
        this._injections = new InjectionManager();
        this._injections.overrideMethod(Meta.Window.prototype, 'allows_resize', original =>
            function () {
                if (!this.get_wm_class() && !this.get_title())
                    return false;
                return original.call(this);
            });
    }

    disable() {
        this._injections.clear();
        this._injections = null;
    }
}
