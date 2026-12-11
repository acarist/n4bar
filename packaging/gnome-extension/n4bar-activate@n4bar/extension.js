// n4bar Activate: thin loader. The real code lives in impl.js; on every enable() it is
// re-imported with a cache-busting query parameter, so
//   gnome-extensions disable n4bar-activate@n4bar && gnome-extensions enable n4bar-activate@n4bar
// loads new code without logging out (the Shell cannot be restarted on Wayland).
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class N4barActivateExtension extends Extension {
    enable() {
        this._enabled = true;
        const uri = this.dir.get_child('impl.js').get_uri() + `?t=${Date.now()}`;
        import(uri).then(mod => {
            if (!this._enabled)
                return;
            this._impl = new mod.Impl();
            this._impl.enable();
        }).catch(e => console.error(`n4bar-activate: failed to load impl.js: ${e}`));
    }

    disable() {
        this._enabled = false;
        this._impl?.disable();
        this._impl = null;
    }
}
