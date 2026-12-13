
[app]

title = DownloadPro
package.name = downloadpro
package.domain = com.downloadpro
p4a.branch = master
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,json,txt

version = 1.0.0

requirements = python3==3.11.5,hostpython3==3.11.5,kivy

orientation = portrait
fullscreen = 0

android.api = 35
android.minapi = 23
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a

android.permissions = INTERNET
android.allow_backup = False
android.accept_sdk_license = True
icon.filename = %(source.dir)s/icon.png
source.include_exts = py,png,jpg,jpeg,kv,json,txt,wav
[buildozer]

log_level = 2
warn_on_root = 1
