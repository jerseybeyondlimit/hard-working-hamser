Hard-working Hamster uses dynamically loaded, independently replaceable Qt and Python components.
This folder covers upstream components, not the licensing of Hard-working Hamster's own source and drawings.

Qt 6.11.3, Qt for Python (PySide6 Essentials) and Shiboken6 6.11.3
  Copyright The Qt Company Ltd and contributors. LGPL v3, see LGPL-3 and GPL-3.
  Unmodified upstream binaries are redistributed as shared libraries. Corresponding source:
  https://download.qt.io/official_releases/qt/6.11/6.11.3/submodules/
  https://code.qt.io/cgit/pyside/pyside-setup.git/?h=v6.11.3
  https://doc.qt.io/qt-6/licenses-used-in-qt.html
  You may replace these libraries with compatible modified versions and debug modifications.
  For macOS, rebuild or locally sign the modified bundle after changing libraries.

CPython 3.12 (Python Software Foundation and contributors), see Python.txt
  https://github.com/python/cpython/tree/v3.12.14
  Portable builds use Astral python-build-standalone and its included upstream notices.
  https://github.com/astral-sh/python-build-standalone

macOS uses PyObjC (MIT), see PyObjC-Cocoa.txt and PyObjC-Quartz.txt
  https://github.com/ronaldoussoren/pyobjc
Linux uses python-xlib (LGPL) and six (MIT), see python-xlib.txt and six.txt
  https://github.com/python-xlib/python-xlib
  https://github.com/benjaminp/six
Native frozen editions use the PyInstaller bootloader and its distribution exception.
  https://pyinstaller.org/ (see PyInstaller.txt)
The Windows build uses the Microsoft Visual C++ runtime distributed with its dependencies.
  https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist
