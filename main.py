import os
import re
import threading
import urllib.request
import urllib.parse
import mimetypes
from datetime import datetime

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.properties import StringProperty, NumericProperty, BooleanProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.progressbar import ProgressBar
from kivy.uix.popup import Popup
from kivy.utils import platform
from kivy.core.audio import SoundLoader

APP_BG = (0.035, 0.055, 0.10, 1)
PANEL = (0.075, 0.105, 0.17, 1)
ACCENT = (0.12, 0.48, 0.98, 1)
MUTED = (0.63, 0.70, 0.82, 1)
WHITE = (0.94, 0.97, 1, 1)
GREEN = (0.15, 0.78, 0.52, 1)
RED = (0.92, 0.28, 0.32, 1)

def nice_size(value):
    if value is None:
        return "Unknown size"
    value = float(value)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"

def safe_filename(name):
    name = os.path.basename(name or "download")
    name = re.sub(r'[^A-Za-z0-9._ -]', '_', name).strip(" .")
    return name[:120] or "download"

class DownloadTask:
    def __init__(self, url, folder, callback):
        self.url = url
        self.folder = folder
        self.callback = callback
        self.cancel_event = threading.Event()
        self.thread = None
        self.status = "Queued"
        self.progress = 0
        self.received = 0
        self.total = None
        self.filename = "download"
        self.path = None

    def cancel(self):
        self.cancel_event.set()

class DownloadProRoot(BoxLayout):
    status_text = StringProperty("Ready to download")
    active_count = NumericProperty(0)

    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", spacing=dp(10), padding=dp(16), **kwargs)
        self.tasks = []
        self.download_dir = os.path.join(App.get_running_app().user_data_dir, "downloads")
        os.makedirs(self.download_dir, exist_ok=True)
        self.completion_sound = SoundLoader.load("download_complete.wav")
        Window.clearcolor = APP_BG
        self.build_ui()
        self.refresh_history()

    def build_ui(self):
        header = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(10))
        brand = BoxLayout(orientation="vertical", spacing=0)
        brand.add_widget(Label(text="[b]DownloadPro[/b]", markup=True, color=WHITE,
                               font_size="23sp", halign="left", valign="middle"))
        brand.add_widget(Label(text="FAST  •  SIMPLE  •  PRIVATE", color=MUTED,
                               font_size="9sp", halign="left", valign="middle"))
        header.add_widget(brand)
        header.add_widget(self.make_button("About", (0.15, 0.22, 0.34, 1), self.show_about,
                                            width=dp(70), height=dp(34), font_size="11sp"))
        header.add_widget(Label(text="⬇", color=ACCENT, font_size="32sp", size_hint_x=None, width=dp(30)))
        self.add_widget(header)

        self.add_widget(Label(text="Download files from links you are allowed to access.",
                              color=MUTED, font_size="12sp", size_hint_y=None, height=dp(24),
                              halign="left", valign="middle"))

        card = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10),
                         size_hint_y=None, height=dp(220))
        card.canvas.before.clear()
        with card.canvas.before:
            from kivy.graphics import Color, RoundedRectangle
            Color(*PANEL)
            card.bg_rect = RoundedRectangle(pos=card.pos, size=card.size, radius=[dp(16)])
        card.bind(pos=lambda w, p: setattr(card.bg_rect, "pos", p),
                  size=lambda w, s: setattr(card.bg_rect, "size", s))
        card.add_widget(Label(text="[b]New download[/b]", markup=True, color=WHITE,
                              font_size="17sp", size_hint_y=None, height=dp(26),
                              halign="left", valign="middle"))
        self.url_input = TextInput(hint_text="Paste file URL (https://...)", multiline=False,
                                   size_hint_y=None, height=dp(48), padding=[dp(12), dp(12)],
                                   background_normal="", background_active="",
                                   background_color=(0.04, 0.07, 0.12, 1),
                                   foreground_color=WHITE, hint_text_color=MUTED,
                                   cursor_color=WHITE)
        card.add_widget(self.url_input)
        actions = GridLayout(cols=2, spacing=dp(8), size_hint_y=None, height=dp(44))
        actions.add_widget(self.make_button("Start download", ACCENT, self.start_download))
        actions.add_widget(self.make_button("Open website", (0.15, 0.22, 0.34, 1), self.open_website))
        card.add_widget(actions)
        self.add_widget(card)

        self.add_widget(Label(text="[b]Active downloads[/b]", markup=True, color=WHITE,
                              font_size="16sp", size_hint_y=None, height=dp(26),
                              halign="left", valign="middle"))
        self.active_box = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        self.active_box.bind(minimum_height=self.active_box.setter("height"))
        active_scroll = ScrollView(size_hint_y=0.40, do_scroll_x=False)
        active_scroll.add_widget(self.active_box)
        self.add_widget(active_scroll)

        row = BoxLayout(size_hint_y=None, height=dp(30))
        row.add_widget(Label(text="[b]Downloaded files[/b]", markup=True, color=WHITE,
                             font_size="16sp", halign="left", valign="middle"))
        row.add_widget(self.make_button("Refresh", (0.15, 0.22, 0.34, 1), self.refresh_history,
                                        width=dp(82), height=dp(30), font_size="11sp"))
        self.add_widget(row)
        self.history_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.history_box.bind(minimum_height=self.history_box.setter("height"))
        history_scroll = ScrollView(size_hint_y=0.35, do_scroll_x=False)
        history_scroll.add_widget(self.history_box)
        self.add_widget(history_scroll)

        self.footer = Label(text="Downloads are stored inside DownloadPro app storage.",
                            color=MUTED, font_size="10sp", size_hint_y=None, height=dp(22))
        self.add_widget(self.footer)

    def make_button(self, text, color, callback, width=None, height=dp(44), font_size="13sp"):
        btn = Button(text=text, size_hint_y=None, height=height, background_normal="",
                     background_down="", background_color=color, color=WHITE,
                     font_size=font_size, bold=True)
        if width:
            btn.size_hint_x = None
            btn.width = width
        btn.bind(on_release=lambda *_: callback())
        return btn

    def show_message(self, title, message):
        content = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(12))
        content.add_widget(Label(text=message, color=WHITE, halign="center"))
        popup = Popup(title=title, content=content, size_hint=(0.88, None), height=dp(190))
        content.add_widget(self.make_button("OK", ACCENT, popup.dismiss))
        popup.open()

    def show_about(self):
        self.show_message(
            "About DownloadPro",
            "DownloadPro\\nVersion 1.0.0\\n\\nDeveloped by Anil Kumar\\n© 2026 Anil Kumar. All Rights Reserved.\\nMade with love in India."
        )

    def open_website(self):
        url = self.url_input.text.strip()
        if not url:
            self.show_message("Website", "Pehle website URL paste karein.")
            return
        if not url.startswith(("https://", "http://")):
            url = "https://" + url
        try:
            if platform == "android":
                from jnius import autoclass
                Intent = autoclass("android.content.Intent")
                Uri = autoclass("android.net.Uri")
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
                PythonActivity.mActivity.startActivity(intent)
            else:
                import webbrowser
                webbrowser.open(url)
        except Exception as exc:
            self.show_message("Could not open website", str(exc))

    def start_download(self):
        url = self.url_input.text.strip()
        if not url:
            self.show_message("Missing URL", "Download link paste karein.")
            return
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            self.show_message("Invalid URL", "Valid http:// ya https:// link use karein.")
            return
        task = DownloadTask(url, self.download_dir, self.on_task_update)
        self.tasks.append(task)
        self.add_task_card(task)
        task.thread = threading.Thread(target=self.download_worker, args=(task,), daemon=True)
        task.thread.start()
        self.url_input.text = ""

    def add_task_card(self, task):
        card = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(5),
                         size_hint_y=None, height=dp(104))
        with card.canvas.before:
            from kivy.graphics import Color, RoundedRectangle
            Color(*PANEL)
            rect = RoundedRectangle(pos=card.pos, size=card.size, radius=[dp(12)])
        card.bind(pos=lambda w, p: setattr(rect, "pos", p), size=lambda w, s: setattr(rect, "size", s))
        top = BoxLayout(size_hint_y=None, height=dp(22))
        name = Label(text=task.filename, color=WHITE, halign="left", shorten=True, shorten_from="right")
        state = Label(text="Connecting…", color=MUTED, size_hint_x=None, width=dp(105), font_size="10sp")
        top.add_widget(name); top.add_widget(state)
        bar = ProgressBar(max=100, value=0, size_hint_y=None, height=dp(8))
        bottom = BoxLayout(size_hint_y=None, height=dp(26))
        info = Label(text="Waiting for server", color=MUTED, font_size="10sp", halign="left")
        cancel = self.make_button("Cancel", RED, lambda: task.cancel(), width=dp(76), height=dp(26), font_size="10sp")
        bottom.add_widget(info); bottom.add_widget(cancel)
        card.add_widget(top); card.add_widget(bar); card.add_widget(bottom)
        self.active_box.add_widget(card)
        task.ui = (name, state, bar, info, card)

    def on_task_update(self, task):
        Clock.schedule_once(lambda dt: self.update_task_ui(task), 0)

    def update_task_ui(self, task):
        if not hasattr(task, "ui"):
            return
        name, state, bar, info, card = task.ui
        name.text = task.filename
        state.text = task.status
        bar.value = task.progress
        if task.total:
            info.text = f"{nice_size(task.received)} / {nice_size(task.total)}"
        else:
            info.text = nice_size(task.received)
        if task.status in ("Completed", "Cancelled", "Failed"):
            card.height = dp(92)
            if task.status == "Completed":
                public_path = getattr(task, "public_path", None)
                if public_path and platform == "android":
                    info.text = f"Saved to {public_path} • {nice_size(task.received)}"
                elif hasattr(task, "error"):
                    info.text = f"App storage only: {task.error[:55]}"
                else:
                    info.text = f"Saved • {nice_size(task.received)}"
                if getattr(self, "completion_sound", None):
                    self.completion_sound.play()
            elif task.status == "Failed":
                info.text = task.error[:90] if hasattr(task, "error") else "Download failed"
            self.refresh_history()

    def download_worker(self, task):
        temp_path = None
        try:
            request = urllib.request.Request(task.url, headers={"User-Agent": "DownloadPro/1.0"})
            with urllib.request.urlopen(request, timeout=25) as response:
                content_type = response.headers.get("Content-Type", "")
                length = response.headers.get("Content-Length")
                task.total = int(length) if length and length.isdigit() else None
                disposition = response.headers.get("Content-Disposition", "")
                match = re.search(r'filename\*?=(?:UTF-8\'\')?["\']?([^"\';]+)', disposition, re.I)
                if match:
                    filename = urllib.parse.unquote(match.group(1))
                else:
                    filename = os.path.basename(urllib.parse.urlparse(response.geturl()).path)
                if not filename:
                    ext = mimetypes.guess_extension(content_type.split(";")[0].strip()) or ".bin"
                    filename = "download" + ext
                task.filename = safe_filename(filename)
                destination = os.path.join(task.folder, task.filename)
                root, ext = os.path.splitext(destination)
                counter = 1
                while os.path.exists(destination):
                    destination = f"{root}_{counter}{ext}"
                    counter += 1
                temp_path = destination + ".part"
                task.status = "Downloading"
                task.callback(task)
                with open(temp_path, "wb") as output:
                    while True:
                        if task.cancel_event.is_set():
                            raise InterruptedError("Cancelled by user")
                        chunk = response.read(128 * 1024)
                        if not chunk:
                            break
                        output.write(chunk)
                        task.received += len(chunk)
                        if task.total:
                            task.progress = min(100, task.received * 100 / task.total)
                        task.callback(task)
                os.replace(temp_path, destination)
                task.path = destination
                # Publish the completed file to the shared Android Downloads collection.
                # MediaStore makes it visible to File Manager without broad storage access.
                if platform == "android":
                    try:
                        task.public_path = self.publish_to_public_downloads(destination, task.filename, content_type)
                    except Exception as export_error:
                        # Keep the completed private copy even if public export fails.
                        task.error = "Public Downloads export failed: " + str(export_error)
                else:
                    task.public_path = destination
                task.status = "Completed"
                task.progress = 100
        except InterruptedError:
            task.status = "Cancelled"
            if temp_path and os.path.exists(temp_path):
                try: os.remove(temp_path)
                except OSError: pass
        except Exception as exc:
            task.status = "Failed"
            task.error = str(exc)
            if temp_path and os.path.exists(temp_path):
                try: os.remove(temp_path)
                except OSError: pass
        task.callback(task)

    def publish_to_public_downloads(self, source_path, filename, content_type):
        """Copy a finished private download into Android's public Download/DownloadPro folder."""
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        ContentValues = autoclass("android.content.ContentValues")
        MediaStoreDownloads = autoclass("android.provider.MediaStore$Downloads")
        Environment = autoclass("android.os.Environment")
        BuildVersion = autoclass("android.os.Build$VERSION")
        activity = PythonActivity.mActivity
        resolver = activity.getContentResolver()
        values = ContentValues()
        values.put("display_name", filename)
        mime = content_type.split(";")[0].strip() if content_type else ""
        if not mime or mime == "application/octet-stream":
            mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        values.put("mime_type", mime)
        values.put("relative_path", "Download/DownloadPro")
        values.put("is_pending", 1)
        collection = MediaStoreDownloads.getContentUri("external")
        item_uri = resolver.insert(collection, values)
        if item_uri is None:
            raise RuntimeError("Android could not create the file in Downloads")
        output = None
        try:
            output = resolver.openOutputStream(item_uri)
            if output is None:
                raise RuntimeError("Could not open the Downloads file for writing")
            with open(source_path, "rb") as source:
                while True:
                    chunk = source.read(64 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
            output.flush()
        except Exception:
            try:
                resolver.delete(item_uri, None, None)
            except Exception:
                pass
            raise
        finally:
            if output is not None:
                output.close()
        published = ContentValues()
        published.put("is_pending", 0)
        resolver.update(item_uri, published, None, None)
        return "Downloads/DownloadPro/" + filename

    def refresh_history(self):
        if not hasattr(self, "history_box"):
            return
        self.history_box.clear_widgets()
        try:
            files = sorted(os.listdir(self.download_dir), key=lambda n: os.path.getmtime(os.path.join(self.download_dir, n)), reverse=True)
        except OSError:
            files = []
        if not files:
            self.history_box.add_widget(Label(text="No downloaded files yet.", color=MUTED,
                                              size_hint_y=None, height=dp(36)))
            return
        for filename in files[:100]:
            path = os.path.join(self.download_dir, filename)
            if not os.path.isfile(path) or filename.endswith(".part"):
                continue
            row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
            details = BoxLayout(orientation="vertical", spacing=0)
            details.add_widget(Label(text=filename, color=WHITE, halign="left", shorten=True,
                                     shorten_from="right", font_size="12sp"))
            try:
                size = nice_size(os.path.getsize(path))
            except OSError:
                size = ""
            details.add_widget(Label(text=size, color=MUTED, halign="left", font_size="10sp"))
            row.add_widget(details)
            row.add_widget(self.make_button("Info", (0.15, 0.22, 0.34, 1),
                                            lambda p=path: self.show_file_info(p),
                                            width=dp(58), height=dp(34), font_size="10sp"))
            self.history_box.add_widget(row)

    def show_file_info(self, path):
        self.show_message("Downloaded file", f"{os.path.basename(path)}\n\nLocation:\n{path}\n\nThis first version keeps files in app-private storage.")

class DownloadProApp(App):
    title = "DownloadPro"
    def build(self):
        return DownloadProRoot()

if __name__ == "__main__":
    DownloadProApp().run()
