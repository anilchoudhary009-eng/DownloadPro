
[app]

title = DownloadPro
package.name = downloadpro
package.domain = com.downloadpro

source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,json,txt,wav

version = 1.0.0
icon.filename = %(source.dir)s/icon.png

requirements = python3==3.11.5,hostpython3==3.11.5,kivy

orientation = portrait
fullscreen = 0

p4a.branch = develop
p4a.commit = d2ee8c5
p4a.source_dir = .p4a

android.api = 35
android.minapi = 23
android.ndk = 27b
android.archs = arm64-v8a, armeabi-v7a

android.permissions = INTERNET
android.allow_backup = False
android.accept_sdk_license = True

[buildozer]

log_level = 2
warn_on_root = 1
