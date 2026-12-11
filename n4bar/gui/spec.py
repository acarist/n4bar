"""Eylem ve serit bileseni tanimlari: palet girdileri, varsayilan degerler, alan listeleri.

Alan tipleri: ("entry", key, baslik, varsayilan, aciklama)
              ("spin",  key, baslik, varsayilan, (min, max, adim, basamak))
              ("switch", key, baslik, varsayilan)
              ("combo", key, baslik, varsayilan, [(deger, etiket), ...])
              ("app", key, baslik)           -> .desktop secici
              ("hotkey", key, baslik)        -> kisayol kaydedici
              ("mode", (anahtar1, anahtar2), baslik, [(anahtar, etiket, varsayilan, aralik)])  -> delta/goto gibi tek secimli
"""
from __future__ import annotations

from ..app import DEFAULT_WIDTHS, STATEFUL

MEDIA_ACTIONS = [("playpause", "Oynat / Duraklat"), ("next", "Sonraki parça"), ("prev", "Önceki parça"),
                 ("stop", "Durdur"), ("play", "Oynat"), ("pause", "Duraklat"),
                 ("mute", "Sessiz (tuş)"), ("volumeup", "Ses + (tuş)"), ("volumedown", "Ses - (tuş)")]

# ---- eylemler (tus, dugme, serit karosu, on_tap) ----
ACTIONS: dict[str, dict] = {
    "app": dict(label="Uygulama", icon="application-x-executable",
                desc="Kurulu bir uygulamayı açar; açıksa penceresini öne getirir",
                defaults={"desktop": ""},
                fields=[("app", "desktop", "Uygulama"),
                        ("switch", "new_window", "Her zaman yeni pencere", False)]),
    "command": dict(label="Komut", icon="utilities-terminal", desc="Kabuk komutu çalıştırır",
                    defaults={"command": ""},
                    fields=[("entry", "command", "Komut", "", "örn. flatpak run org.gimp.GIMP")]),
    "url": dict(label="URL", icon="web-browser", desc="Bağlantıyı varsayılan tarayıcıda açar",
                defaults={"url": "https://"},
                fields=[("entry", "url", "Adres", "https://", "")]),
    "hotkey": dict(label="Klavye kısayolu", icon="input-keyboard", desc="Tuş kombinasyonu gönderir (uinput)",
                   defaults={"keys": ""},
                   fields=[("hotkey", "keys", "Kısayol")]),
    "media": dict(label="Medya", icon="multimedia-player", desc="Oynat/duraklat, sonraki, önceki...",
                  defaults={"action": "playpause"},
                  fields=[("combo", "action", "Medya eylemi", "playpause", MEDIA_ACTIONS)]),
    "volume": dict(label="Ses ±", icon="audio-volume-high", desc="Sesi artırır/azaltır ya da sabit değere ayarlar",
                   defaults={"delta": 5},
                   fields=[("mode", ("delta", "set"), "Ses",
                            [("delta", "Değiştir (±%)", 5, (-100, 100, 1)), ("set", "Sabitle (%)", 50, (0, 100, 1))])]),
    "mute": dict(label="Sessiz", icon="audio-volume-muted", desc="Hoparlörü sessize alır / açar (durumlu)", defaults={}, fields=[]),
    "mic": dict(label="Mikrofon", icon="microphone-sensitivity-high", desc="Tüm mikrofonları kapatır / açar (durumlu)", defaults={}, fields=[]),
    "camera": dict(label="Kamera", icon="camera-web", desc="Kamerayı kapatır / açar (uvcvideo, sudo kuralı gerekir)", defaults={}, fields=[]),
    "dnd": dict(label="Rahatsız etme", icon="notifications-disabled", desc="GNOME bildirim afişlerini kapatır / açar", defaults={}, fields=[]),
    "lock": dict(label="Kilit", icon="system-lock-screen", desc="Oturumu kilitler", defaults={}, fields=[]),
    "page": dict(label="Şerit sayfası", icon="go-next", desc="Dokunmatik şerit sayfasını değiştirir",
                 defaults={"delta": 1},
                 fields=[("mode", ("delta", "goto"), "Sayfa",
                          [("delta", "İleri / geri (adım)", 1, (-10, 10, 1)), ("goto", "Belirli sayfa (no)", 1, (1, 50, 1))])]),
    "keypage": dict(label="Tuş sayfası", icon="input-keyboard", desc="Tuş sayfasını değiştirir",
                    defaults={"delta": 1},
                    fields=[("mode", ("delta", "goto"), "Tuş sayfası",
                             [("delta", "İleri / geri (adım)", 1, (-10, 10, 1)), ("goto", "Belirli sayfa (no)", 1, (1, 50, 1))])]),
    "brightness": dict(label="Parlaklık", icon="display-brightness", desc="Cihaz ekran parlaklığı",
                       defaults={"delta": 10},
                       fields=[("mode", ("delta", "set"), "Parlaklık",
                                [("delta", "Değiştir (±)", 10, (-100, 100, 1)), ("set", "Sabitle", 60, (0, 100, 1))])]),
    "sleep": dict(label="Ekran uyku", icon="video-display", desc="Cihaz ekranını kapatır / açar (durumlu)", defaults={}, fields=[]),
}

# ---- serit bilesenleri (widget) ----
WIDGETS: dict[str, dict] = {
    "clock": dict(label="Saat", icon="preferences-system-time", desc="Saat, altında tarih (strftime)",
                  defaults={"format": "%H:%M", "sub": "%d %b %a"},
                  fields=[("entry", "format", "Saat biçimi", "%H:%M", "strftime, örn. %H:%M"),
                          ("entry", "sub", "Alt satır", "%d %b %A", "strftime, örn. %d %b %a")]),
    "date": dict(label="Tarih", icon="x-office-calendar", desc="Tarih ve gün adı",
                 defaults={"format": "%d.%m"},
                 fields=[("entry", "format", "Tarih biçimi", "%d.%m", "strftime")]),
    "cpu": dict(label="CPU", icon="utilities-system-monitor", desc="İşlemci kullanımı ve çubuk",
                defaults={}, fields=[("entry", "label", "Başlık", "CPU", "")]),
    "gpu": dict(label="GPU", icon="video-display", desc="GPU kullanımı, sıcaklık, VRAM",
                defaults={}, fields=[("entry", "label", "Başlık", "GPU", "")]),
    "ram": dict(label="RAM", icon="drive-harddisk", desc="Bellek kullanımı",
                defaults={}, fields=[("entry", "label", "Başlık", "RAM", "")]),
    "volume_widget": dict(label="Ses göstergesi", icon="audio-volume-high", type="volume",
                          desc="Ses yüzdesi ve çubuk; dokununca sessize alır",
                          defaults={"on_tap": {"type": "mute"}},
                          fields=[("entry", "label", "Başlık", "Ses", "")]),
    "text": dict(label="Metin / komut çıktısı", icon="text-x-generic", desc="Sabit metin ya da komut çıktısının ilk satırı",
                 defaults={"text": "Merhaba"},
                 fields=[("entry", "label", "Başlık", "", "isteğe bağlı küçük başlık"),
                         ("entry", "text", "Metin", "", "sabit metin (komut boşsa)"),
                         ("entry", "command", "Komut", "", "çıktısının ilk satırı gösterilir"),
                         ("spin", "interval", "Yenileme (sn)", 5, (1, 3600, 1, 0)),
                         ("spin", "size", "Yazı boyutu", 28, (10, 90, 1, 0))]),
    "spacer": dict(label="Boşluk", icon="view-more-horizontal", desc="Görünmez boşluk", defaults={}, fields=[]),
}

WIDGET_TYPES = {v.get("type", k) for k, v in WIDGETS.items()}       # config'teki type degerleri
STRIP_ACTION_TYPES = [t for t in ACTIONS if t != "volume"]           # "volume" seritte gostergedir
KEY_ACTION_TYPES = list(ACTIONS)
KNOB_ACTION_TYPES = list(ACTIONS)

PALETTE = [
    ("Eylemler", [(t, ACTIONS[t]) for t in ACTIONS]),
    ("Şerit bileşenleri", [(k, WIDGETS[k]) for k in WIDGETS]),
]


def palette_entry(pid: str) -> dict | None:
    return ACTIONS.get(pid) or WIDGETS.get(pid)


def type_label(t: str) -> str:
    for k, v in WIDGETS.items():
        if v.get("type", k) == t:
            return v["label"]
    if t in ACTIONS:
        return ACTIONS[t]["label"]
    return t or "Yok"


def action_label(t: str) -> str:
    """Eylem baglaminda etiket (tus/dugme): 'volume' -> 'Ses ±'."""
    if t in ACTIONS:
        return ACTIONS[t]["label"]
    return type_label(t)


def type_icon(t: str) -> str:
    for k, v in WIDGETS.items():
        if v.get("type", k) == t:
            return v["icon"]
    return ACTIONS.get(t, {}).get("icon", "image-missing")


def new_action(pid: str) -> dict:
    """Tus/dugme/on_tap icin yeni eylem sozlugu."""
    spec = ACTIONS[pid]
    return {"type": pid, **{k: (dict(v) if isinstance(v, dict) else v) for k, v in spec["defaults"].items()}}


def new_strip_item(pid: str) -> dict:
    """Palet girdisinden serit karosu."""
    spec = palette_entry(pid)
    t = spec.get("type", pid)
    item = {"type": t}
    item.update({k: (dict(v) if isinstance(v, dict) else v) for k, v in spec["defaults"].items()})
    item["width"] = DEFAULT_WIDTHS.get(t, 150)
    if pid in ACTIONS:
        item["label"] = spec["label"] if pid not in ("app",) else ""
        if pid not in STATEFUL and pid != "app":
            item["icon"] = spec["icon"]
    return item


def strip_spec_for(t: str) -> dict:
    """Serit karosu tipi -> alan tanimi (widget veya eylem)."""
    for k, v in WIDGETS.items():
        if v.get("type", k) == t:
            return v
    return ACTIONS.get(t, dict(label=t, icon="", desc="", defaults={}, fields=[]))


def summarize(action: dict | None) -> str:
    """Eylemin kisa ozeti (dugme kartlari, listeler)."""
    if not action:
        return "—"
    t = action.get("type", "")
    lab = action_label(t)
    if t == "app":
        return f"{lab}: {action.get('desktop') or action.get('app') or '?'}"
    if t == "command":
        return f"{lab}: {action.get('command', '')[:24]}"
    if t == "url":
        return f"{lab}: {action.get('url', '')[:24]}"
    if t == "hotkey":
        return f"{lab}: {action.get('keys', '')}"
    if t == "media":
        return f"{lab}: {dict(MEDIA_ACTIONS).get(action.get('action'), action.get('action'))}"
    if t in ("volume", "brightness"):
        return f"{lab} {action['set']}" if "set" in action else f"{lab} {int(action.get('delta', 0)):+d}"
    if t in ("page", "keypage"):
        return f"{lab} → {action['goto']}" if "goto" in action else f"{lab} {int(action.get('delta', 1)):+d}"
    return lab
