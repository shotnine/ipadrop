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

Once an IPA from the inbox is installed, the IPAs there are deleted (BariStore keeps its own copy).

And once an app is installed, the done message has a button that opens it.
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
INBOX = os.path.join(DOCS, "BariStore Inbox")      # shown in Files under a-Shell; the IPA taken last stays until it is installed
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


def ipas():
    """What tells each IPA in the inbox (not in the other folders, which other Shortcuts use)."""
    try:
        names = [n for n in os.listdir(INBOX) if not n.startswith(".")]
    except OSError:
        return []
    paths = [os.path.join(INBOX, n) for n in names]
    return [mark(p) for p in paths if os.path.isfile(p) and is_ipa(p)]


def clear(path):
    """BariStore installed `path`. When it came from here, the IPAs that were in the inbox as it was opened go; one
    that came since stays."""
    if path != LAST.get("path"):
        return
    for m in LAST.pop("there", []):
        if os.path.isfile(m[0]) and mark(m[0]) == m:
            forget(m[0])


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
            raise app.TaskError(("No IPA there yet" if again else "No new IPA was handed over") + " (add-on 6). The BariStore Inbox and Shortcuts folders of %s have: %s." % (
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
        there = LAST.get("there", [])
        if given != LAST.get("path"):
            take(given)
            there = ipas() + ([mark(given)] if os.path.dirname(given) != os.path.realpath(INBOX) else [])
        LAST.update(path=path, at=time.time(), there=there)
        with self.lock:
            n = (self.i["added"] or {}).get("id", 0) + 1
            self.i["added"] = {"id": n, "path": path, "url": "", "name": info.name, "bundle_id": info.id,
                               "version": info.version, "size": os.path.getsize(path),
                               "icon_url": icons.ipa_icon_url(path),
                               "info": {"extensions": info.extensions, "removable": info.removable,
                                        "watch": info.watch}}
        return "%s %s" % (info.name, info.version)

    app.App.fetch_ipa = fetch_ipa
    offer_open(app)


def offer_open(app):
    """After an install, the done message's button (task.next) opens the app, unless BariStore has a button of its
    own for it (LiveContainer's certificate)."""
    signed = app.App.sign_and_install

    def sign_and_install(self, job, ipa, opts, reuse, entry, *args, **kw):
        done = signed(self, job, ipa, opts, reuse, entry, *args, **kw)
        self.opens_next = entry
        return done

    def then_open(install):
        def run(self, *args, **kw):
            self.opens_next = None
            done = install(self, *args, **kw)
            e = self.opens_next
            with self.lock:
                task = self.i["task"]
                if e is not None and e.bundle_id and task and not task.get("next"):
                    task["next"] = {"label": "Open app", "action": "open_app", "bundle_id": e.bundle_id, "name": e.name}
            return done
        return run

    app.App.sign_and_install = sign_and_install
    app.App.install_version = then_open(app.App.install_version)
    local = then_open(app.App.install_local)

    def install_local(self, path, *args, **kw):
        done = local(self, path, *args, **kw)
        try:
            clear(path)
        except OSError as e:
            app.log("inbox: %s" % e)
        return done

    app.App.install_local = install_local


def ask_ios(rt, bundle_id):
    """iOS asked to open an app by its identifier, from a-Shell's own process. No public call does that, so this one
    may be refused, or be gone in some iOS: then False. Never on the main thread, which it could hold up."""
    import ctypes
    if rt is None:
        return False
    with rt.pool():
        space = rt.send(rt.cls("LSApplicationWorkspace"), "defaultWorkspace")
        if not rt.responds(space, "openApplicationWithBundleID:"):
            return False
        return bool(rt.send(space, "openApplicationWithBundleID:", rt.string(bundle_id),
                            restype=ctypes.c_bool, argtypes=[ctypes.c_void_p]))


def patch_actions(web):
    """The page's action open_app."""
    original = web.action

    def launch(app, bundle_id, name):
        """Over BariStore's connection to the device, as its JIT starts apps."""
        from baristore.app import TaskError
        from baristore.device import jit
        s = app.near_device()
        app.step("Opening %s" % name)
        try:
            jit.launch(s, bundle_id, False)
        except (jit.JitError, OSError, RuntimeError) as e:
            web.log("open app: %s: %s" % (bundle_id, e))
            raise TaskError("%s is installed, but iOS did not let BariStore open it. Open it from the Home Screen." % name)
        return ""

    def action(app, r, server):
        if r.get("action") != "open_app":
            return original(app, r, server)
        from baristore import install
        e = next((e for e in install.installed() if e.bundle_id == r.get("bundle_id")), None)
        if e is None:
            return {"ok": False, "message": "BariStore did not install this app."}
        try:
            opened = ask_ios(getattr(server.bridge, "rt", None), e.bundle_id)
        except Exception as error:
            web.log("open app: %s" % error)
            opened = False
        web.log("open app: %s %s" % (e.bundle_id, "opened" if opened else "not opened by iOS, trying the device connection"))
        if opened:
            return {"ok": True, "message": "opened"}
        if not app.spawn("Opening %s" % e.name, dict(r), lambda a: launch(a, e.bundle_id, e.name), False):
            return {"ok": False, "message": web.BUSY}
        return {"ok": True, "message": "started"}

    web.action = action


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
;(() => {
  // BariStore's own next step shows no refusal; this one's is shown.
  const next = nextStep;
  nextStep = () => {
    const n = S?.task?.next;
    if (n?.action !== "open_app") return next();
    act("dismiss").then(() => actShown("open_app", n));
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
                    patch_actions(module)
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
    print("Installed (add-on 6). Quit BariStore if it runs, then start it again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
elif __name__ == "baristore_files":
    sys.meta_path.insert(0, Hook())
