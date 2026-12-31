#!/usr/bin/env bash
# Sends test files through the code the app uses (Linux: needs 7z, zip, unrar, python3). Uses a real IPA of about 1 MB.
set -euo pipefail
cd "$(dirname "$0")"
export PATH=~/.local/share/swiftly/bin:$HOME/.local/bin:$PATH
ipa=$(realpath "${1:-../scrollstitch/xtool/ScrollStitch-0.1.4.ipa}")
(cd Dev && swift build -c release 2>&1 | grep -E "error|Complete" || true)
bin=$(cd Dev && swift build -c release --show-bin-path)/ipadrop-dev
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
mkdir -p "$t/in/sub" "$t/BariStore Inbox"; cp "$ipa" "$t/in/sub/My App.ipa"; echo hello >"$t/in/readme.txt"; cp "$ipa" "$t/plain.ipa"; cp "$ipa" "$t/renamed.zip"
cd "$t/in"
zip -qr ../one.zip . ; zip -q0r ../stored.zip . ; 7z a -bso0 ../one.7z . ; 7z a -bso0 -psecret ../locked.7z . ; 7z a -bso0 -psecret -mhe=on ../hidden.7z . ; 7z a -bso0 -psecret -tzip ../locked.zip .
zip -q ../none.zip readme.txt; cp "$ipa" two.ipa; 7z a -bso0 ../two.7z . ; cd ..
head -c $(($(stat -c %s one.7z) / 2)) one.7z >cut.7z; echo junk >junk.ipa
# No rar packer is free, so a RAR5 file with stored content is written by hand; unrar checks it.
python3 - "$ipa" one.rar <<'P'
import sys, zlib
def v(n):
    o = b""
    while n > 127: o += bytes([n & 127 | 128]); n >>= 7
    return o + bytes([n])
def block(b):
    b = v(len(b)) + b
    return zlib.crc32(b).to_bytes(4, "little") + b
d = open(sys.argv[1], "rb").read(); n = b"sub/My App.ipa"
f = v(2) + v(2) + v(len(d)) + v(4) + v(len(d)) + v(0o644) + zlib.crc32(d).to_bytes(4, "little") + v(0) + v(1) + v(len(n)) + n
open(sys.argv[2], "wb").write(b"Rar!\x1a\x07\x01\x00" + block(v(1) + v(0) + v(0)) + block(f) + d + block(v(5) + v(0) + v(0)))
P
unrar t -inul one.rar && echo "unrar accepts the test rar"
echo "one.7z: $(stat -c %s one.7z) bytes"; bad=0; want=$(sha256sum <"$ipa")
try() { # name of the check, expected answer, expected file or "", arguments
  local what=$1 expect=$2 file=$3; shift 3
  rm -rf "BariStore Inbox"/* ; local got; got=$("$bin" "$@" 2>&1 || true)
  local ok=yes; [[ $got == $expect ]] || ok=no
  if [[ -n $file ]]; then [[ $(sha256sum <"BariStore Inbox/$file") == "$want" ]] || ok=no; else [[ -z $(ls -A "BariStore Inbox") ]] || ok=no; fi
  [[ -z $(find "BariStore Inbox" -name '.ipadrop*') ]] || ok=no
  [[ $ok == yes ]] || bad=1; echo "$ok  $what: $got"
}
i="BariStore Inbox"
try "plain ipa" "sent plain.ipa" plain.ipa plain.ipa "$i"
try "ipa named zip" "sent renamed.ipa" renamed.ipa renamed.zip "$i"
head -c $(($(stat -c %s one.rar) / 2)) one.rar >cut.rar
try "cut-off rar" "error *" "" cut.rar "$i"
for a in one.zip stored.zip one.7z one.rar; do try "$a" "sent My App.ipa" "My App.ipa" $a "$i"; done
try "parent folder" "sent plain.ipa" plain.ipa plain.ipa .
try "two ipas" "choose *My App.ipa*two.ipa*" "" two.7z "$i"
try "two, one chosen" "sent two.ipa" two.ipa two.7z "$i" two.ipa
try "no ipa" "error There is no IPA in none.zip." "" none.zip "$i"
zip -q -Psecret -r classic.zip in; 7z a -bso0 -psecret locked2.7z ./in
for a in locked.zip classic.zip locked.7z hidden.7z; do
  e=-; [[ $a != classic.zip ]] || e="in/sub/My App.ipa"
  try "$a, no password" "needs password" "" $a "$i" "$e"
  try "$a, wrong one" "wrong password" "" $a "$i" "$e" nope
  try "$a, right one" "sent My App.ipa" "My App.ipa" $a "$i" "$e" secret
done
try "two, locked" "choose *" "" locked2.7z "$i" - secret; try "two, locked, chosen" "sent two.ipa" two.ipa locked2.7z "$i" in/two.ipa secret
try "cut off" "error *" "" cut.7z "$i"; try "junk" "error *not an IPA*" "" junk.ipa "$i"
[[ $bad == 0 ]] && echo "all passed" || { echo "FAILED"; exit 1; }
