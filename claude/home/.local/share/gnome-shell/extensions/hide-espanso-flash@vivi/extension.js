// Each time Espanso starts, it opens a 256x256 rainbow window for a moment to ask which
// keys (Shift, Ctrl...) are held down. It needs the window, so let it open, but unseen.
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class HideEspansoFlash extends Extension {
    enable() {
        global.window_manager.connectObject('map', (_wm, actor) => {
            // Clip it to nothing: GNOME's opening animation would undo a change of opacity.
            if (actor.meta_window.get_wm_class() === 'Espanso.SyncTool')
                actor.set_clip(0, 0, 0, 0);
        }, this);
    }

    disable() {
        global.window_manager.disconnectObject(this);
    }
}
