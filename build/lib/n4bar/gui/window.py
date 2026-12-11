"""Main window and application: header bar (service status, save-apply), tabs, menus."""
from __future__ import annotations

import os
import tomllib

from gi.repository import Adw, Gio, GLib, Gtk

from .. import __version__
from ..i18n import _
from .device_view import DeviceView
from .editors import PropertyPanel
from .icons import warm_up_async
from .logview import LogView
from .model import ConfigModel, example_path
from .palette import ActionPalette, DND_PALETTE
from .settings_page import SettingsPage
from .util import confirm, install_css, run_async

SERVICE = "n4bar"
APP_ID = "org.n4bar.Settings"


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app, model: ConfigModel):
        super().__init__(application=app, title=_("n4bar Settings"), default_width=1500, default_height=920)
        self.model = model
        self.toasts = Adw.ToastOverlay()
        self.set_content(self.toasts)
        tv = Adw.ToolbarView()
        self.toasts.set_child(tv)

        # ---- header bar
        hb = Adw.HeaderBar()
        tv.add_top_bar(hb)
        self.stack = Adw.ViewStack()
        switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        hb.set_title_widget(switcher)

        status_box = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
        self.status_dot = Gtk.Label(label="●")
        self.status_dot.add_css_class("status-dot")
        self.status_label = Gtk.Label(label=_("Service: …"))
        status_box.append(self.status_dot)
        status_box.append(self.status_label)
        hb.pack_start(status_box)
        svc_menu = Gio.Menu()
        svc_menu.append(_("Start"), "win.svc-start")
        svc_menu.append(_("Stop"), "win.svc-stop")
        svc_menu.append(_("Restart"), "win.svc-restart")
        svc_btn = Gtk.MenuButton(icon_name="system-run-symbolic", menu_model=svc_menu, tooltip_text=_("Manage the service (systemctl --user)"))
        hb.pack_start(svc_btn)

        self.save_btn = Gtk.Button(label=_("Save and apply"), tooltip_text=_("Writes config.toml and restarts the service (Ctrl+S)"))
        self.save_btn.add_css_class("suggested-action")
        self.save_btn.connect("clicked", lambda *_: self.save_and_apply())
        hb.pack_end(self.save_btn)
        menu = Gio.Menu()
        sec = Gio.Menu()
        sec.append(_("Reload from file"), "win.reload")
        sec.append(_("Import…"), "win.import")
        sec.append(_("Export…"), "win.export")
        menu.append_section(None, sec)
        sec2 = Gio.Menu()
        sec2.append(_("Reset to defaults (config.example.toml)"), "win.reset")
        sec2.append(_("Save only (do not apply)"), "win.save-only")
        menu.append_section(None, sec2)
        sec3 = Gio.Menu()
        sec3.append(_("About"), "win.about")
        menu.append_section(None, sec3)
        hb.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True))

        # ---- tabs
        tv.set_content(self.stack)
        self.device_view = DeviceView(model)
        self.palette = ActionPalette()
        self.props = PropertyPanel(model, self.device_view)
        self.device_view.connect("selection-changed", lambda *_: self.props.rebuild())
        self.device_view.connect("message", lambda _v, msg: self.toast(msg))
        self.palette.connect("assign", self._palette_assign)

        center = Gtk.ScrolledWindow(hexpand=True, vexpand=True)
        center.set_child(self.device_view)
        self.props.set_size_request(380, -1)
        self.palette.set_size_request(240, -1)
        inner = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, hexpand=True, position=820)
        inner.set_start_child(center); inner.set_resize_start_child(True); inner.set_shrink_start_child(False)
        inner.set_end_child(self.props); inner.set_resize_end_child(False); inner.set_shrink_end_child(False)
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, position=270)
        paned.set_start_child(self.palette); paned.set_resize_start_child(False); paned.set_shrink_start_child(False)
        paned.set_end_child(inner); paned.set_resize_end_child(True); paned.set_shrink_end_child(False)
        self.stack.add_titled_with_icon(paned, "device", _("Device"), "input-touchpad-symbolic")
        self.settings = SettingsPage(model)
        self.stack.add_titled_with_icon(self.settings, "settings", _("General settings"), "preferences-system-symbolic")
        self.log = LogView()
        self.stack.add_titled_with_icon(self.log, "log", _("Log"), "utilities-terminal-symbolic")

        # ---- actions
        for name, cb in (("svc-start", lambda: self.service("start")), ("svc-stop", lambda: self.service("stop")),
                         ("svc-restart", lambda: self.service("restart")), ("reload", self.reload),
                         ("import", self.import_file), ("export", self.export_file), ("reset", self.reset_defaults),
                         ("save-only", lambda: self.save_and_apply(apply=False)), ("save", self.save_and_apply),
                         ("about", self.about)):
            act = Gio.SimpleAction.new(name, None)
            act.connect("activate", lambda _a, _p, f=cb: f())
            self.add_action(act)
        app.set_accels_for_action("win.save", ["<Control>s"])
        app.set_accels_for_action("win.reload", ["<Control>r"])

        model.connect("dirty-changed", lambda _m, d: self._update_title())
        self._update_title()
        self.connect("close-request", self._close_request)
        self._poll_service()
        GLib.timeout_add_seconds(3, self._poll_service)
        warm_up_async()

    # ---------- general
    def toast(self, msg: str, timeout: int = 4):
        self.toasts.add_toast(Adw.Toast(title=msg, timeout=timeout))

    def _update_title(self):
        self.set_title(("● " if self.model.dirty else "") + _("n4bar Settings"))

    def _palette_assign(self, _p, pid):
        sel = self.device_view.selection
        if sel is None:
            self.toast(_("Select a key or a strip tile first (or drag from the palette)."))
            return
        if sel[0] == "key":
            self.device_view.drop_on_key(sel[2], DND_PALETTE + pid)
        elif sel[0] == "strip":
            self.device_view.drop_on_strip(sel[2] + 1, DND_PALETTE + pid)
        elif sel[0] == "strippage":
            self.device_view.drop_on_strip(None, DND_PALETTE + pid)
        else:
            self.toast(_("Knob actions are chosen in the panel on the right."))

    # ---------- service
    def _poll_service(self):
        run_async(["systemctl", "--user", "show", SERVICE, "-p", "LoadState,ActiveState,SubState"], self._service_state, timeout=5)
        return True

    def _service_state(self, rc, out, err):
        props = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
        load, active, sub = props.get("LoadState", ""), props.get("ActiveState", ""), props.get("SubState", "")
        for c in ("status-ok", "status-bad", "status-warn"):
            self.status_dot.remove_css_class(c)
        if rc != 0 or load == "not-found":
            self.status_label.set_text(_("Service: not installed"))
            self.status_dot.add_css_class("status-warn")
        elif active == "active":
            self.status_label.set_text(_("Service: running"))
            self.status_dot.add_css_class("status-ok")
        elif active == "activating":
            self.status_label.set_text(_("Service: starting"))
            self.status_dot.add_css_class("status-warn")
        elif active == "failed":
            self.status_label.set_text(_("Service: failed (see the log)"))
            self.status_dot.add_css_class("status-bad")
        else:
            self.status_label.set_text(_("Service: stopped ({state})").format(state=sub or active))
            self.status_dot.add_css_class("status-bad")

    def service(self, verb: str, then=None):
        def done(rc, out, err):
            if rc == 0:
                self.toast({"start": _("Service started"), "stop": _("Service stopped"), "restart": _("Service restarted")}[verb])
            else:
                self.toast(_("systemctl {verb} failed: {err}").format(verb=verb, err=err.strip() or out.strip() or rc), 8)
            self._poll_service()
            if then:
                then(rc)
        run_async(["systemctl", "--user", verb, SERVICE], done, timeout=30)

    # ---------- save / load
    def save_and_apply(self, apply: bool = True):
        try:
            path = self.model.save()
        except OSError as e:
            self.toast(_("Could not save: {err}").format(err=e), 8)
            return
        if apply:
            self.service("restart", then=lambda rc: self.toast(_("Saved and applied") if rc == 0 else _("Saved; the service could not be restarted"), 5))
        else:
            self.toast(_("Saved: {path}").format(path=path))

    def reload(self):
        def do():
            try:
                self.model.load_file()
                self.toast(_("Reloaded from file"))
            except (OSError, tomllib.TOMLDecodeError) as e:
                self.toast(_("Could not load: {err}").format(err=e), 8)
        if self.model.dirty:
            confirm(self, _("Changes will be lost"), _("Unsaved changes will be discarded and the file read again."), _("Reload"), do, destructive=True)
        else:
            do()

    def reset_defaults(self):
        p = example_path()
        if not os.path.exists(p):
            self.toast(_("Example file not found: {path}").format(path=p), 8)
            return

        def do():
            with open(p, "rb") as f:
                self.model.set_data(tomllib.load(f), dirty=True)
            self.toast(_("Default configuration loaded; use “Save and apply” to apply it."))
        confirm(self, _("Reset to defaults?"), _("All settings will be replaced with the contents of config.example.toml (nothing is written until you save)."), _("Reset"), do, destructive=True)

    def _toml_filters(self):
        f = Gtk.FileFilter(name="TOML (*.toml)")
        f.add_pattern("*.toml")
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(f)
        return store

    def import_file(self):
        dlg = Gtk.FileDialog(title=_("Import configuration"), filters=self._toml_filters())

        def done(d, res):
            try:
                gf = d.open_finish(res)
            except GLib.Error:
                return
            try:
                with open(gf.get_path(), "rb") as f:
                    raw = tomllib.load(f)
                self.model.set_data(raw, dirty=True)
                self.toast(_("Imported: {name} — use “Save and apply” to apply it.").format(name=os.path.basename(gf.get_path())))
            except (OSError, tomllib.TOMLDecodeError) as e:
                self.toast(_("Could not import: {err}").format(err=e), 8)
        dlg.open(self, None, done)

    def export_file(self):
        dlg = Gtk.FileDialog(title=_("Export configuration"), filters=self._toml_filters(), initial_name="n4bar-config.toml")

        def done(d, res):
            try:
                gf = d.save_finish(res)
            except GLib.Error:
                return
            try:
                with open(gf.get_path(), "w", encoding="utf-8") as f:
                    f.write(self.model.to_toml())
                self.toast(_("Exported: {path}").format(path=gf.get_path()))
            except OSError as e:
                self.toast(_("Could not write: {err}").format(err=e), 8)
        dlg.save(self, None, done)

    def about(self):
        dlg = Adw.AboutDialog(application_name=_("n4bar Settings"), application_icon="preferences-desktop-keyboard",
                              developer_name="n4bar", version=__version__,
                              comments=_("Settings for the standalone Linux driver for the Mirabox Stream Dock N4 Pro / N4 Pro E.\n"
                                         "Previews use the same renderer as the service; only the service talks to the device."),
                              website="https://github.com/acarist/n4bar", issue_url="https://github.com/acarist/n4bar/issues",
                              license_type=Gtk.License.MIT_X11)
        dlg.present(self)

    # ---------- closing
    def _close_request(self, *_):
        if not self.model.dirty:
            return False
        dlg = Adw.AlertDialog(heading=_("Unsaved changes"), body=_("Your changes have not been applied to the device. What would you like to do?"))
        dlg.add_response("cancel", _("Cancel"))
        dlg.add_response("discard", _("Close without saving"))
        dlg.add_response("save", _("Save and apply"))
        dlg.set_response_appearance("discard", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("save")
        dlg.set_close_response("cancel")

        def resp(d, r):
            if r == "discard":
                self.model._set_dirty(False)
                self.close()
            elif r == "save":
                try:
                    self.model.save()
                except OSError as e:
                    self.toast(_("Could not save: {err}").format(err=e), 8)
                    return
                run_async(["systemctl", "--user", "restart", SERVICE], lambda *_: None, timeout=30)
                self.close()
        dlg.connect("response", resp)
        dlg.present(self)
        return True


class SettingsApp(Adw.Application):
    def __init__(self, config_path=None, quit_after: float = 0, screenshot: str | None = None):
        flags = Gio.ApplicationFlags.NON_UNIQUE if quit_after else Gio.ApplicationFlags.DEFAULT_FLAGS
        super().__init__(application_id=APP_ID, flags=flags)
        self.config_path, self.quit_after, self.screenshot = config_path, quit_after, screenshot
        self.win = None

    def do_activate(self):
        if self.win is None:
            install_css()
            model = ConfigModel(self.config_path)
            self.win = MainWindow(self, model)
            if self.quit_after:
                GLib.timeout_add(int(self.quit_after * 1000), self._auto_quit)
        self.win.present()

    def _auto_quit(self):
        if self.screenshot:
            try:
                _snapshot_window(self.win, self.screenshot)
            except Exception as e:  # noqa: BLE001
                print("could not take screenshot:", e)
        self.win.model._set_dirty(False)
        self.win.close()
        return False


def _snapshot_window(win: Gtk.Window, path: str) -> None:
    """Renders the window to a PNG (for development/testing)."""
    from gi.repository import Graphene
    w, h = win.get_width(), win.get_height()
    paintable = Gtk.WidgetPaintable.new(win)
    snap = Gtk.Snapshot()
    paintable.snapshot(snap, w, h)
    node = snap.to_node()
    if node is None:
        raise RuntimeError("empty render")
    renderer = win.get_native().get_renderer()
    tex = renderer.render_texture(node, Graphene.Rect().init(0, 0, w, h))
    tex.save_to_png(path)
    print("screenshot:", path)
