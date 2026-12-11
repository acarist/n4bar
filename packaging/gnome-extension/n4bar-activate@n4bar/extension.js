// n4bar Activate: ince yukleyici. Asil kod impl.js'de; her enable() icin onbellegi
// atlatan bir sorgu parametresiyle yeniden import edilir, boylece
//   gnome-extensions disable n4bar-activate@n4bar && gnome-extensions enable n4bar-activate@n4bar
// oturumu kapatmadan yeni kodu yukler (Wayland'da Shell yeniden baslatilamaz).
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
        }).catch(e => console.error(`n4bar-activate: impl.js yuklenemedi: ${e}`));
    }

    disable() {
        this._enabled = false;
        this._impl?.disable();
        this._impl = null;
    }
}
