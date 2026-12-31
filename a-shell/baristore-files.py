#!/usr/bin/env python3
"""BariStore add-on: open an IPA file from the share sheet.

    python3 baristore-files.py            install (run it in a-Shell, with BariStore closed)
    python3 baristore-files.py remove     take it out again

A Shortcut saves the shared IPA in the folder BariStore Inbox (Save File), or uses a-Shell's Put File, and opens
    ashell://baristore%20open%20ipa%20https://ipa-file.invalid/newest
BariStore takes that as any IPA link. For this one address the add-on hands it the newest IPA of those folders
instead of downloading: BariStore still shows the app and asks before it installs. BariStore's own files are not
changed, only its small start command gets one line, put back after each BariStore update.

BariStore's Add IPA page also gets a button, Open most recent IPA: the newest IPA of the same folders, also one
that was opened before. So an IPA saved to BariStore Inbox by hand (Save to Files) needs no Shortcut.
"""

import json
import os
import re
import shutil
import sys
import time
import zipfile

HOST = "ipa-file.invalid"       # .invalid never exists on the internet (RFC 2606)
DOCS = os.path.join(os.path.expanduser("~"), "Documents")
MINE = os.path.join(DOCS, ".baristore-files.py")
COMMAND = os.path.join(DOCS, "bin", "baristore")
INBOX = os.path.join(DOCS, "BariStore Inbox")      # shown in Files under a-Shell; the IPA taken last stays, for the button
TAKEN = os.path.join(DOCS, ".baristore-files.json")     # which IPA that is
AGAIN = "/recent"               # the button's address: an IPA taken before counts too
MARK = "# baristore-files"
try:
    STARTED_IN = os.getcwd()
except OSError:
    STARTED_IN = ""
BEFORE = "from baristore import launcher"
LINE = ('try: exec(compile(open(%r).read(), "baristore-files", "exec"), {"__name__": "baristore_files"})  %s\n'
        "except Exception as e: print('baristore-files is off:', e)  %s\n")


def folders():
    """Where a Shortcut leaves files: our own folder (Save File), and Put File's, named in a-Shell's environment."""
    found = []
    for f in (INBOX, os.environ.get("SHORTCUTS"), os.environ.get("GROUP"), STARTED_IN if "/AppGroup/" in STARTED_IN else ""):
        if f and os.path.isdir(f) and os.path.realpath(f) not in found:
            found.append(os.path.realpath(f))
    return found


def is_ipa(path):
    """By what is in it: a share can drop the .ipa from the name."""
    try:
        with zipfile.ZipFile(path) as z:
            return any(re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n) for n in z.namelist())
    except (OSError, zipfile.BadZipFile, ValueError):
        return False


def mark(path):
    """What tells one delivery from another: the same name saved again is a new one."""
    s = os.stat(path)
    return [os.path.realpath(path), s.st_size, s.st_ctime]


def taken():
    try:
        with open(TAKEN, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def take(path):
    """`path` was opened: it stays for the button, the one opened before it goes."""
    before, now = taken(), mark(path)
    if before == now:
        return
    if before and before[0] != now[0] and os.path.isfile(before[0]) and mark(before[0]) == before:
        forget(before[0])
    with open(TAKEN, "w", encoding="utf-8") as f:
        json.dump(now, f)


def newest(again=False):
    """(the IPA put in the folders last or None, what is there, for the message). One taken before counts only
    `again`: a Shortcut that delivered nothing must not open the last app as if it were the new one.
    By change time: a copy keeps the modification time of its original."""
    old = None if again else taken()
    files, seen = [], []
    for folder in folders():
        for n in os.listdir(folder):
            p = os.path.join(folder, n)
            if n.startswith("."):
                continue
            if os.path.isfile(p):
                files.append((os.stat(p).st_ctime, p))
                seen.append("%s (%.1f MB)" % (n[:60], os.path.getsize(p) / 1e6))
            else:
                seen.append(n[:60] + "/")
    for _, p in sorted(files, reverse=True):
        if is_ipa(p) and (old is None or mark(p) != old):
            return p, seen
    return None, seen


def forget(path):
    """A copy in our folders goes; the shared file stays where it was. a-Shell can leave a copy locked."""
    try:
        if hasattr(os, "chflags"):
            os.chflags(path, 0)
        os.remove(path)
    except OSError:
        pass


LAST = {}       # the IPA given last: a link that comes twice gets it again instead of an error


def patch(app):
    """BariStore's App.fetch_ipa, which answers a link's IPA, with the one address of ours taken first."""
    original = app.App.fetch_ipa

    def fetch_ipa(self, url):
        if url.split("/")[2:3] != [HOST]:
            return original(self, url)
        from baristore import icons, state
        from baristore.sign import bundle
        self.step("Adding the IPA")
        again = url.endswith(AGAIN)
        given, seen = newest(again)
        if given is None and not again and LAST and time.time() - LAST["at"] < 120 and os.path.isfile(LAST["path"]):
            given = LAST["path"]
        if given is None:
            raise app.TaskError(("No IPA there yet" if again else "No new IPA was handed over") + " (add-on 4). The BariStore Inbox and Shortcuts folders of %s have: %s." % (
                "a-Shell mini" if os.environ.get("APPNAME") == "a-Shell-mini" else "a-Shell",
                ", ".join(seen[:8]) or "nothing"))
        folder = state.path("ipas")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "added-%s.ipa" % os.urandom(6).hex())
        try:
            shutil.copyfile(given, path)
            info = bundle.peek(path)
        except BaseException:
            if os.path.exists(path):
                os.remove(path)
            raise
        if given != LAST.get("path"):
            take(given)
        LAST.update(path=path, at=time.time())
        with self.lock:
            n = (self.i["added"] or {}).get("id", 0) + 1
            self.i["added"] = {"id": n, "path": path, "url": "", "name": info.name, "bundle_id": info.id,
                               "version": info.version, "size": os.path.getsize(path),
                               "icon_url": icons.ipa_icon_url(path),
                               "info": {"extensions": info.extensions, "removable": info.removable,
                                        "watch": info.watch}}
        return "%s %s" % (info.name, info.version)

    app.App.fetch_ipa = fetch_ipa


# Added to the page's store.js as it is served. The row goes under Choose a file; a page that changed keeps its own.
BUTTON = """
;(() => {
  const page = VIEWS.addipa;
  if (!page) return;
  VIEWS.addipa = (p) => {
    const html = page(p), row = html.indexOf("pickIpa()"), end = html.indexOf("</button>", row);
    if (row < 0 || end < 0) return html;
    const cut = end + "</button>".length;
    return html.slice(0, cut) + navRow("fetchIpa('https://%s%s')", sq("ipa", COLOURS.blue), "Open most recent IPA") + html.slice(cut);
  };
})();
""" % (HOST, AGAIN)


def patch_page(web):
    """The page's files come through web.py's pkgutil: store.js gets the button after it."""
    real = web.pkgutil

    class Files:
        def __getattr__(self, name):
            return getattr(real, name)

        def get_data(self, package, name):
            data = real.get_data(package, name)
            return data + BUTTON.encode() if name == "page/store.js" and data else data

    web.pkgutil = Files()


class Hook:
    """Patches BariStore's modules whenever they are imported: at the start, and again when an update loads the new
    build."""

    def find_spec(self, name, path=None, target=None):
        if name not in ("baristore.app", "baristore.web"):
            return None
        from importlib.machinery import PathFinder
        spec = PathFinder.find_spec(name, path)
        if spec is None or spec.loader is None:
            return None
        run = spec.loader.exec_module

        def exec_module(module):
            run(module)
            try:
                if name == "baristore.web":
                    patch_page(module)
                else:
                    patch(module)
                    add_line()      # an update brought a new start command
            except Exception as e:
                print("baristore-files is off:", e)

        spec.loader.exec_module = exec_module
        return spec


def write(text):
    with open(COMMAND + ".files", "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(COMMAND + ".files", 0o755)
    os.replace(COMMAND + ".files", COMMAND)


def without(text):
    return "".join(x for x in text.splitlines(True) if MARK not in x)


def add_line():
    with open(COMMAND, encoding="utf-8") as f:
        text = f.read()
    if MARK in text:
        return
    if text.count("\n" + BEFORE) != 1:
        raise RuntimeError("this BariStore starts in a way this add-on does not know")
    write(text.replace("\n" + BEFORE, "\n" + LINE % (MINE, MARK, MARK) + BEFORE))


def main():
    if not os.path.isfile(COMMAND):
        print("BariStore is not installed in this a-Shell.")
        return 1
    if sys.argv[1:] == ["remove"]:
        with open(COMMAND, encoding="utf-8") as f:
            write(without(f.read()))
        if os.path.exists(MINE):
            os.remove(MINE)
        if os.path.exists(TAKEN):
            os.remove(TAKEN)
        print("Removed. Quit BariStore and start it again.")
        return 0
    if os.path.realpath(__file__) != os.path.realpath(MINE):
        shutil.copyfile(__file__, MINE)
    with open(COMMAND, encoding="utf-8") as f:
        write(without(f.read()))
    add_line()
    os.makedirs(INBOX, exist_ok=True)
    print("Installed (add-on 4). Quit BariStore if it runs, then start it again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
elif __name__ == "baristore_files":
    sys.meta_path.insert(0, Hook())
