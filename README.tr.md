# n4bar

*English: [README.md](README.md)*

Mirabox Stream Dock **N4 Pro / N4 Pro E** (USB `5548:1021`, `5548:1008`) için bağımsız bir
Linux aracı. Üretici yazılımı Linux'ta yok; bu araç cihazla doğrudan USB-HID üzerinden konuşur
ve dokunmatik şeridi üreticinin "Touch Bar Mode"una benzer şekilde kullanır:

- Şeritte **sayfalar**: parmakla sola/sağa kaydırınca sayfa değişir, sayfa adı kısa süre görünür.
- Şerit karoları: **saat**, tarih, **CPU**, **RAM**, **ses** (çubuk + yüzde), serbest metin /
  komut çıktısı, ve dokununca çalışan eylemler (uygulama, komut, URL, klavye kısayolu, medya).
- 10 fiziksel tuş: simge + etiket + eylem; **tuş sayfaları** (örn. Uygulamalar / Toplantı), düğmeyle geçiş.
- Durumlu tuşlar: hoparlör, mikrofon, kamera, rahatsız etme kapalıyken tuş kırmızıya döner.
- 4 döner düğme: sola/sağa çevirme ve basma eylemleri (ses, parlaklık, sayfa, medya...).
- Düğme LED renkleri, ekran parlaklığı, titreşim, boşta karartma.
- Sürükle-bırak ve canlı önizlemeli **ayar penceresi** (`n4bar gui`, GTK4 + libadwaita).
- Arayüz dilleri: Türkçe ve İngilizce (sistem dilinden seçilir, bkz. [Diller](#diller)).

OpenDeck veya başka bir Stream Deck yazılımına ihtiyaç duymaz. **Aynı anda OpenDeck ile
çalıştırmayın**; iki program cihaza çizmeye çalışır ve ekran karışır.

![N4 Pro şematik çizimi: şerit, on tuş ve dört düğme](docs/images/device.png)

*Cihazın şematik çizimi: şerit ve tuş görselleri çizicinin gerçek çıktısıdır
(`config.example.toml`), fotoğraf değildir.*

## Ekran görüntüleri

![Ayar penceresi tanıtımı](docs/images/demo.gif)

*Tanıtım: tuş seçme, paletten kısayol bırakma, şerit karosu düzenleme, metin karosu ekleme, düğme
eylemleri, durumlu tuş sayfası, genel ayarlar ve günlük. ([MP4 sürümü](docs/images/demo.mp4))*

| | |
|---|---|
| ![Cihaz sekmesi (Türkçe)](docs/images/gui-device-tr.png) *Cihaz sekmesi, Türkçe* | ![Cihaz sekmesi (İngilizce)](docs/images/gui-device-en.png) *Cihaz sekmesi, İngilizce* |
| ![Tuş düzenleyici](docs/images/gui-key-editor.png) *Tuş özellikleri: etiket, simge, uygulama seçici* | ![Şerit düzenleyici](docs/images/gui-strip-editor.png) *Şerit karosu düzenleyici; karo sığmayınca 784 px çubuğu kırmızıya döner* |
| ![Düğme düzenleyici](docs/images/gui-knob-editor.png) *Düğme çevirme / basma eylemleri* | ![Durumlu tuş](docs/images/gui-stateful-key-tr.png) *Durumlu tuş (mikrofon), açık/kapalı simge ve etiket alanları* |
| ![Genel ayarlar](docs/images/gui-settings.png) *Genel ayarlar* | ![Şerit önizlemesi](docs/images/strip-preview.png) *`n4bar preview` çıktısı: cihaza gönderilen 800x148 şerit görseli* |

Görseller `tools/capture_screenshots.py` ve `tools/device_mockup.py` ile üretilir.

## Gereksinimler (CachyOS / Arch)

```bash
sudo pacman -S python-pillow python-psutil python-evdev librsvg
```

- `python-pillow`: zorunlu (çizim)
- `python-psutil`: isteğe bağlı (CPU/RAM; yoksa /proc okunur)
- `python-evdev`: `hotkey` ve `media` eylemleri için (uinput sanal klavye)
- `librsvg` (`rsvg-convert`): SVG simgeler için

## Kurulum

### Arch / CachyOS

Hazır paketler projenin kendi pacman deposundan gelir (GitHub Pages üzerinde). `/etc/pacman.conf`
dosyasına ekleyin:

```ini
[n4bar]
SigLevel = Optional TrustAll
Server = https://acarist.github.io/n4bar
```

sonra:

```bash
sudo pacman -Syu n4bar
systemctl --user enable --now n4bar
n4bar gui
```

Seçenekler: [sürümler sayfasından](https://github.com/acarist/n4bar/releases)
`n4bar-X.Y.Z-1-any.pkg.tar.zst` dosyasını indirip `sudo pacman -U <dosya>` ile kurmak, ya da
paketler AUR'da yayınlandığında `yay -S n4bar` (en son commit için `n4bar-git`).

Paket başlatıcıyı, systemd kullanıcı birimini (`/usr/lib/systemd/user/n4bar.service`), udev
kuralını, uygulama menüsü girdisini ve GNOME uzantısını kurar. udev kuralının uygulanması için
cihazı bir kez çıkarıp takın; uzantıyı `gnome-extensions enable n4bar-activate@n4bar` ile
etkinleştirin. Örnek config ilk çalıştırmada `~/.config/n4bar/config.toml` olarak kopyalanır.
PKGBUILD dosyaları `packaging/aur/` altındadır.

### Depodan

```bash
./install.sh
```

Bu adım `~/.local/bin/n4bar` başlatıcısını, `~/.config/n4bar/config.toml` örnek ayarını,
`n4bar.service` systemd kullanıcı servisini ve uygulama menüsüne **n4bar Ayarları** kısayolunu kurar.
Cihaz için udev kuralı yoksa sudo ile ekler.

```bash
n4bar run                              # önce elle deneyin, Ctrl-C ile çıkın
systemctl --user enable --now n4bar    # oturum açılınca otomatik başlasın
```

## Komutlar

| Komut | İşlev |
|---|---|
| `n4bar gui` | grafik ayar arayüzü (bkz. [Ayar arayüzü](#ayar-arayüzü)) |
| `n4bar list` | bağlı cihazları gösterir |
| `n4bar events --raw` | ham olayları yazdırır (dokunma X/Y, kaydırma, düğme kodları) |
| `n4bar test-strip` | şeride numaralı test deseni çizer |
| `n4bar preview --out strip.png` | config'e göre şeridi PNG'ye çizer, cihaz gerekmez |
| `n4bar run` | servis döngüsü |

Askıya alma sonrası cihaz kendi ekranını sıfırlar; n4bar dönüşü saat sıçramasından algılayıp cihazı yeniden başlatır. Ayrıca `full_refresh_seconds` (varsayılan 300) aralığıyla tüm görselleri yeniden gönderir.

## Ayar arayüzü

`n4bar gui` (uygulama menüsünde **n4bar Ayarları**) üreticinin Stream Dock uygulamasına benzer,
GTK4 + libadwaita ile yazılmış bir ayar penceresi açar:

- **Cihaz** sekmesi: tuş sayfası seçilebilir 2x5 tuş ızgarası, 800x148 şerit önizlemesi ve 4 düğme.
  Görseller servisle **aynı çizici** (`App.render_key` / `render_strip`) ile üretilir; pencere cihaza
  dokunmaz, cihazı yalnızca servis kullanır.
- Soldaki **palet**: eylemler (uygulama, komut, URL, kısayol, medya, ses, sessiz, mikrofon, kamera,
  rahatsız etme, kilit, sayfa, tuş sayfası, parlaklık, ekran uyku) ve şerit bileşenleri (saat, tarih,
  CPU, GPU, RAM, ses göstergesi, metin/komut çıktısı, boşluk). Bir girdiyi tuşa ya da şeride
  **sürükleyip bırakın**; ya da hedefi seçip paletteki girdiye **çift tıklayın**. Şeritteki karolar
  sürüklenerek sıralanır; 784 px bütçe çubukta görünür, sığmayan karolar kırmızı listelenir.
- Sağdaki **özellik paneli**: etiket, simge (sistem simge temalarında arama + dosya seçme), eylem
  tipine göre alanlar (kurulu `.desktop` listesi, kısayol yakalayıcı, medya eylemi, ses/parlaklık
  delta, sayfa hedefi...), durumlu eylemler için `icon_on/icon_off/label_on/label_off`.
- Sayfa çubukları: şerit ve tuş sayfalarını ekle / sil / yeniden adlandır / sırala. Düğme kartına
  tıklayınca sola/sağa çevirme ve basma eylemleri düzenlenir.
- **Genel ayarlar**: parlaklık, LED parlaklığı ve 4 LED rengi, titreşim, boşta karartma, tam
  yenileme aralığı, kaydırma yönü, tema, GPU kartı, sayfa adı gösterim süresi.
- **Günlük**: `journalctl --user -u n4bar` çıktısı.
- Başlık çubuğu: servis durumu ve başlat/durdur/yeniden başlat; **Kaydet ve Uygula** config.toml'u
  yazar (önce `config.toml.bak` yedeği alır) ve servisi yeniden başlatır. Menüden içe/dışa aktarma ve
  `config.example.toml`'a dönme. Kaydedilmemiş değişiklik varsa kapanırken sorar.

Gereksinim: `sudo pacman -S python-gobject gtk4 libadwaita` (GNOME masaüstünde genellikle kurulu).
Depo dili İngilizcedir (kod, yorumlar, `README.md`); bu dosya Türkçe çevirisidir.
Arayüzün yazdığı TOML, `n4bar/tomlwrite.py` ile üretilir; yorumlar korunmaz ama tüm alanlar aynen
yazılır (`tests/test_config_roundtrip.py`, `python3 -m unittest`).

## Diller

Pencere ve cihaza çizilen metinler ("Sessiz", "Mik. kapalı" gibi) sistem dilini izler: yerel ayar
`tr_*` ise Türkçe, değilse İngilizce. `N4BAR_LANG=tr n4bar gui` ile (ya da servis biriminde
`Environment=N4BAR_LANG=tr`) zorlanabilir. Çeviriler `n4bar/locale/<kod>.json` dosyalarındadır;
yeni dil eklemek için [CONTRIBUTING.md](CONTRIBUTING.md) (İngilizce).

## Yapılandırma

Dosya: `~/.config/n4bar/config.toml` (örnek: `config.example.toml`). Değişiklikten sonra
`systemctl --user restart n4bar` (ya da `n4bar gui` → Kaydet ve Uygula).

Şerit 800 px geniştir. Her karonun `width` değeri (varsayılan 150) ve aralarda 10 px boşluk
vardır; sığmayan karo uyarıyla atlanır. `n4bar preview` ile sayfayı görmeden önce deneyin.

Karo tipleri:

| type | alanlar | açıklama |
|---|---|---|
| `clock` | `format`, `sub` | saat (strftime), altında tarih |
| `date` | `format` | tarih |
| `cpu`, `ram`, `gpu` | `label` | yüzde ve çubuk; GPU sıcaklık ve VRAM da gösterir (AMD sysfs / nvidia-smi) |
| `volume` | `label`, `on_tap` | varsayılan ses çıkışı; dokununca sessize alır |
| `text` | `text` veya `command`, `interval`, `size` | sabit metin ya da komut çıktısının ilk satırı |
| `spacer` | `width` | boşluk |
| `app` | `desktop`, `new_window` | `.desktop` adı; simge ve etiket oradan alınır. Uygulama açıksa penceresi öne gelir (GNOME uzantısı gerekir), `new_window = true` ile her zaman yeni pencere |
| `command` | `command` | kabuk komutu |
| `url` | `url` | `xdg-open` |
| `hotkey` | `keys` | örn. `ctrl+alt+t`, `super+a` |
| `media` | `action` | `playpause`, `next`, `prev`, `mute`, `volumeup`... |
| `mute` | | sessiz aç/kapat |
| `page` | `delta` veya `goto` | şerit sayfası değiştir |
| `keypage` | `delta` veya `goto` | tuş sayfası değiştir |
| `mic` | | tüm mikrofonları sessize al / aç |
| `camera` | | kamerayı kapat / aç (uvcvideo; sudo kuralı gerekir, bkz. packaging/n4bar-sudoers) |
| `dnd` | | GNOME bildirim afişlerini kapat / aç |
| `lock` | | oturumu kilitle |

Tuş sayfaları `[[keypages]]` (her biri `name` ve `[[keypages.keys]]`, `index` 1..10, sol üstten; tek sayfa için eski `[[keys]]` de çalışır) ve düğme (`[[knobs]]`, `index` 1..4) eylemleri aynı
tipleri `action = { type = "...", ... }` biçiminde kullanır. Ek eylemler: `volume`
(`delta`/`set`), `brightness` (`delta`/`set`), `sleep` (ekranı kapat/aç).

Simge: tema adı (`firefox`, `utilities-terminal`, `media-playback-start`) ya da dosya yolu
(`~/icons/x.png`). Tek renkli sembolik simgeler otomatik olarak tema metin rengine boyanır.

## Nasıl çalışıyor

Panel tek bir 800x480 LCD'dir; dokunmatik şerit bunun 800x148 piksellik bölgesidir. Araç şeridi
tek parça JPEG olarak `BGPIC` komutuyla çizer, tuşlara `BAT` ile 112x112 JPEG yükler, cihazın
`ACK OK` / `ACK ARX` raporlarından tuş, düğme, dokunma (X/Y) ve kaydırma olaylarını çözer.
Ayrıntılar `n4bar/protocol.py` içinde. Bu cihazda (firmware `V4.N4 Pro E_HJDF.02.015`)
yatay kaydırma bazen `0x38`/`0x39`, bazen `0xB1`/`0xB2` kodlarıyla gelir; yön bu yüzden öncelikle parmak hareketinden (dokunma X farkı) hesaplanır.

Kaynaklar: Mirabox resmi SDK (`StreamDock-Device-SDK`), `kriomant/mirabox`,
`ambiso/opendeck-akp05` ve `mirajazz`.

## Uygulama açıksa öne getirme (GNOME uzantısı)

Wayland'da bir pencereyi dışarıdan odaklamanın tek yolu GNOME Shell içinden geçer. `packaging/gnome-extension/n4bar-activate@n4bar` küçük bir uzantıdır: D-Bus'ta `org.n4bar.Activate` adını alır ve `Activate("firefox.desktop")` çağrısında Shell'in Dash tıklamasıyla aynı şeyi yapar (çalışıyorsa son pencereyi odaklar, değilse başlatır). `install.sh` uzantıyı kopyalayıp etkinleştirir; Wayland'da bazen oturumu kapatıp açmak gerekir. Uzantı yoksa `app` eylemi eski davranışa (`gtk-launch`) düşer.

Elle test:

```bash
gdbus call --session --dest org.n4bar.Activate --object-path /org/n4bar/Activate --method org.n4bar.Activate.Activate firefox.desktop
```

## Kamera tuşu için sudo kuralı

`camera` eylemi `uvcvideo` çekirdek modülünü kaldırıp yükler; root gerektirir. Şifresiz izin için:

```bash
sudo install -m 440 packaging/n4bar-sudoers /etc/sudoers.d/n4bar
```

Dosyadaki `USERNAME` yerine kendi kullanıcı adınızı yazın. Kural olmadan tuş hata loglar, başka bir şey yapmaz.

## Sorun giderme

- `No device found`: `lsusb | grep 5548`, udev kuralı ve `ls -l /dev/hidraw*` izinlerine bakın.
- Kısayollar çalışmıyor: `python-evdev` kurulu mu, `/dev/uinput` yazılabilir mi
  (`packaging/40-n4bar.rules` uaccess verir; cihazı çıkarıp takın ya da yeniden giriş yapın).
- Şerit bozuk/karışık: OpenDeck kapalı mı? `pgrep -a opendeck`.
- Dokunma yanlış karoya gidiyor: `n4bar events --raw` ile X değerlerine bakın; karolar
  config'deki sırayla soldan sağa dizilir.
