// n4bar Activate: D-Bus org.n4bar.Activate
//   Activate(app_id)   : raises the app's most recent window if it is running, otherwise launches it
//   IsRunning(app_id)  : whether the app is running
//   ListRunning()      : IDs of running apps
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const IFACE = `
<node>
  <interface name="org.n4bar.Activate">
    <method name="Activate">
      <arg type="s" direction="in" name="app_id"/>
      <arg type="b" direction="out" name="ok"/>
    </method>
    <method name="IsRunning">
      <arg type="s" direction="in" name="app_id"/>
      <arg type="b" direction="out" name="running"/>
    </method>
    <method name="ListRunning">
      <arg type="as" direction="out" name="app_ids"/>
    </method>
  </interface>
</node>`;

export class Impl {
    enable() {
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, this);
        this._dbus.export(Gio.DBus.session, '/org/n4bar/Activate');
        this._ownerId = Gio.bus_own_name(Gio.BusType.SESSION, 'org.n4bar.Activate',
            Gio.BusNameOwnerFlags.REPLACE | Gio.BusNameOwnerFlags.ALLOW_REPLACEMENT, null, null, null);
    }

    disable() {
        if (this._ownerId) {
            Gio.bus_unown_name(this._ownerId);
            this._ownerId = 0;
        }
        this._dbus?.unexport();
        this._dbus = null;
    }

    _lookup(id) {
        if (!id.endsWith('.desktop'))
            id += '.desktop';
        return Shell.AppSystem.get_default().lookup_app(id);
    }

    _focusWindow(win) {
        // An external (D-Bus) request carries no user timestamp, so
        // meta_window_activate degrades to an "X is ready" notification. We set focus directly.
        const t = global.get_current_time();
        if (win.minimized)
            win.unminimize();
        const ws = win.get_workspace();
        const active = global.workspace_manager.get_active_workspace();
        if (ws && ws !== active)
            ws.activate_with_focus(win, t);
        else
            win.focus(t);
        win.raise();
        if (Main.overview.visible)
            Main.overview.hide();
    }

    Activate(id) {
        const app = this._lookup(id);
        if (!app)
            return false;
        if (app.state === Shell.AppState.RUNNING) {
            const wins = app.get_windows().filter(w => !w.skip_taskbar);
            if (wins.length) {
                // get_windows() puts the most recently used window first
                this._focusWindow(wins[0]);
                return true;
            }
        }
        app.activate();
        return true;
    }

    IsRunning(id) {
        const app = this._lookup(id);
        return !!app && app.state === Shell.AppState.RUNNING;
    }

    ListRunning() {
        return Shell.AppSystem.get_default().get_running().map(a => a.get_id());
    }
}
