"""Ana pencere ve uygulama: baslik cubugu (servis durumu, kaydet-uygula), sekmeler, menuler."""
from __future__ import annotations

import os
import tomllib

from gi.repository import Adw, Gio, GLib, Gtk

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
        super().__init__(application=app, title="n4bar Ayarları", default_width=1500, default_height=920)
        self.model = model
        self.toasts = Adw.ToastOverlay()
        self.set_content(self.toasts)
        tv = Adw.ToolbarView()
        self.toasts.set_child(tv)

        # ---- baslik cubugu
        hb = Adw.HeaderBar()
        tv.add_top_bar(hb)
        self.stack = Adw.ViewStack()
        switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        hb.set_title_widget(switcher)

        status_box = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
        self.status_dot = Gtk.Label(label="●")
        self.status_dot.add_css_class("status-dot")
        self.status_label = Gtk.Label(label="Servis: …")
        status_box.append(self.status_dot)
        status_box.append(self.status_label)
        hb.pack_start(status_box)
        svc_menu = Gio.Menu()
        svc_menu.append("Başlat", "win.svc-start")
        svc_menu.append("Durdur", "win.svc-stop")
        svc_menu.append("Yeniden başlat", "win.svc-restart")
        svc_btn = Gtk.MenuButton(icon_name="system-run-symbolic", menu_model=svc_menu, tooltip_text="Servisi yönet (systemctl --user)")
        hb.pack_start(svc_btn)

        self.save_btn = Gtk.Button(label="Kaydet ve Uygula", tooltip_text="config.toml'u yazar ve servisi yeniden başlatır (Ctrl+S)")
        self.save_btn.add_css_class("suggested-action")
        self.save_btn.connect("clicked", lambda *_: self.save_and_apply())
        hb.pack_end(self.save_btn)
        menu = Gio.Menu()
        sec = Gio.Menu()
        sec.append("Dosyadan yeniden yükle", "win.reload")
        sec.append("İçe aktar…", "win.import")
        sec.append("Dışa aktar…", "win.export")
        menu.append_section(None, sec)
        sec2 = Gio.Menu()
        sec2.append("Varsayılana dön (config.example.toml)", "win.reset")
        sec2.append("Yalnızca kaydet (uygulamadan)", "win.save-only")
        menu.append_section(None, sec2)
        sec3 = Gio.Menu()
        sec3.append("Hakkında", "win.about")
        menu.append_section(None, sec3)
        hb.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True))

        # ---- sekmeler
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
        self.stack.add_titled_with_icon(paned, "device", "Cihaz", "input-touchpad-symbolic")
        self.settings = SettingsPage(model)
        self.stack.add_titled_with_icon(self.settings, "settings", "Genel ayarlar", "preferences-system-symbolic")
        self.log = LogView()
        self.stack.add_titled_with_icon(self.log, "log", "Günlük", "utilities-terminal-symbolic")

        # ---- eylemler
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

    # ---------- genel
    def toast(self, msg: str, timeout: int = 4):
        self.toasts.add_toast(Adw.Toast(title=msg, timeout=timeout))

    def _update_title(self):
        self.set_title(("● " if self.model.dirty else "") + "n4bar Ayarları")

    def _palette_assign(self, _p, pid):
        sel = self.device_view.selection
        if sel is None:
            self.toast("Önce bir tuş ya da şerit karosu seçin (ya da paletten sürükleyin).")
            return
        if sel[0] == "key":
            self.device_view.drop_on_key(sel[2], DND_PALETTE + pid)
        elif sel[0] == "strip":
            self.device_view.drop_on_strip(sel[2] + 1, DND_PALETTE + pid)
        elif sel[0] == "strippage":
            self.device_view.drop_on_strip(None, DND_PALETTE + pid)
        else:
            self.toast("Düğme eylemleri sağdaki panelden seçilir.")

    # ---------- servis
    def _poll_service(self):
        run_async(["systemctl", "--user", "show", SERVICE, "-p", "LoadState,ActiveState,SubState"], self._service_state, timeout=5)
        return True

    def _service_state(self, rc, out, err):
        props = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
        load, active, sub = props.get("LoadState", ""), props.get("ActiveState", ""), props.get("SubState", "")
        for c in ("status-ok", "status-bad", "status-warn"):
            self.status_dot.remove_css_class(c)
        if rc != 0 or load == "not-found":
            self.status_label.set_text("Servis: kurulu değil")
            self.status_dot.add_css_class("status-warn")
        elif active == "active":
            self.status_label.set_text("Servis: çalışıyor")
            self.status_dot.add_css_class("status-ok")
        elif active == "activating":
            self.status_label.set_text("Servis: başlıyor")
            self.status_dot.add_css_class("status-warn")
        elif active == "failed":
            self.status_label.set_text("Servis: hata (günlüğe bakın)")
            self.status_dot.add_css_class("status-bad")
        else:
            self.status_label.set_text(f"Servis: durdu ({sub or active})")
            self.status_dot.add_css_class("status-bad")

    def service(self, verb: str, then=None):
        def done(rc, out, err):
            if rc == 0:
                self.toast({"start": "Servis başlatıldı", "stop": "Servis durduruldu", "restart": "Servis yeniden başlatıldı"}[verb])
            else:
                self.toast(f"systemctl {verb} başarısız: {err.strip() or out.strip() or rc}", 8)
            self._poll_service()
            if then:
                then(rc)
        run_async(["systemctl", "--user", verb, SERVICE], done, timeout=30)

    # ---------- kaydet / yukle
    def save_and_apply(self, apply: bool = True):
        try:
            path = self.model.save()
        except OSError as e:
            self.toast(f"Kaydedilemedi: {e}", 8)
            return
        if apply:
            self.service("restart", then=lambda rc: self.toast("Kaydedildi ve uygulandı" if rc == 0 else "Kaydedildi; servis yeniden başlatılamadı", 5))
        else:
            self.toast(f"Kaydedildi: {path}")

    def reload(self):
        def do():
            try:
                self.model.load_file()
                self.toast("Dosyadan yeniden yüklendi")
            except (OSError, tomllib.TOMLDecodeError) as e:
                self.toast(f"Yüklenemedi: {e}", 8)
        if self.model.dirty:
            confirm(self, "Değişiklikler kaybolacak", "Kaydedilmemiş değişiklikler atılıp dosya yeniden okunacak.", "Yeniden yükle", do, destructive=True)
        else:
            do()

    def reset_defaults(self):
        p = example_path()
        if not os.path.exists(p):
            self.toast(f"Örnek dosya bulunamadı: {p}", 8)
            return

        def do():
            with open(p, "rb") as f:
                self.model.set_data(tomllib.load(f), dirty=True)
            self.toast("Varsayılan yapılandırma yüklendi; uygulamak için “Kaydet ve Uygula”.")
        confirm(self, "Varsayılana dönülsün mü?", "Tüm ayarlar config.example.toml içeriğiyle değiştirilecek (kaydedene kadar dosyaya dokunulmaz).", "Varsayılana dön", do, destructive=True)

    def _toml_filters(self):
        f = Gtk.FileFilter(name="TOML (*.toml)")
        f.add_pattern("*.toml")
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(f)
        return store

    def import_file(self):
        dlg = Gtk.FileDialog(title="Yapılandırma içe aktar", filters=self._toml_filters())

        def done(d, res):
            try:
                gf = d.open_finish(res)
            except GLib.Error:
                return
            try:
                with open(gf.get_path(), "rb") as f:
                    raw = tomllib.load(f)
                self.model.set_data(raw, dirty=True)
                self.toast(f"İçe aktarıldı: {os.path.basename(gf.get_path())} — uygulamak için “Kaydet ve Uygula”.")
            except (OSError, tomllib.TOMLDecodeError) as e:
                self.toast(f"İçe aktarılamadı: {e}", 8)
        dlg.open(self, None, done)

    def export_file(self):
        dlg = Gtk.FileDialog(title="Yapılandırmayı dışa aktar", filters=self._toml_filters(), initial_name="n4bar-config.toml")

        def done(d, res):
            try:
                gf = d.save_finish(res)
            except GLib.Error:
                return
            try:
                with open(gf.get_path(), "w", encoding="utf-8") as f:
                    f.write(self.model.to_toml())
                self.toast(f"Dışa aktarıldı: {gf.get_path()}")
            except OSError as e:
                self.toast(f"Yazılamadı: {e}", 8)
        dlg.save(self, None, done)

    def about(self):
        dlg = Adw.AboutDialog(application_name="n4bar Ayarları", application_icon="preferences-desktop-keyboard",
                              developer_name="n4bar", version="0.2",
                              comments="Mirabox Stream Dock N4 Pro / N4 Pro E için bağımsız Linux aracının ayar arayüzü.\n"
                                       "Önizlemeler servisle aynı çizici ile üretilir; cihaza yalnızca servis yazar.",
                              website="https://github.com/acarist/n4bar", issue_url="https://github.com/acarist/n4bar/issues",
                              license_type=Gtk.License.MIT_X11)
        dlg.present(self)

    # ---------- kapanis
    def _close_request(self, *_):
        if not self.model.dirty:
            return False
        dlg = Adw.AlertDialog(heading="Kaydedilmemiş değişiklikler", body="Değişiklikler cihaza uygulanmadı. Ne yapmak istersiniz?")
        dlg.add_response("cancel", "Vazgeç")
        dlg.add_response("discard", "Kaydetmeden kapat")
        dlg.add_response("save", "Kaydet ve Uygula")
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
                    self.toast(f"Kaydedilemedi: {e}", 8)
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
                print("ekran goruntusu alinamadi:", e)
        self.win.model._set_dirty(False)
        self.win.close()
        return False


def _snapshot_window(win: Gtk.Window, path: str) -> None:
    """Pencereyi PNG'ye cizer (gelistirme/test icin)."""
    from gi.repository import Graphene
    w, h = win.get_width(), win.get_height()
    paintable = Gtk.WidgetPaintable.new(win)
    snap = Gtk.Snapshot()
    paintable.snapshot(snap, w, h)
    node = snap.to_node()
    if node is None:
        raise RuntimeError("bos cizim")
    renderer = win.get_native().get_renderer()
    tex = renderer.render_texture(node, Graphene.Rect().init(0, 0, w, h))
    tex.save_to_png(path)
    print("ekran goruntusu:", path)
