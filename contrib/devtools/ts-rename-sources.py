#!/usr/bin/env python3
# Copyright (c) 2026-present The SHA256Coin developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Re-attach the translations of source strings that were renamed in the code.

The GUI source strings say "SHA256Coin" (the code was renamed), but the
translation files (src/qt/locale/bitcoin_*.ts, imported from upstream) still
contain the "Bitcoin" wording as <source>, so Qt finds no translation for those
strings. This script finds the messages whose <source> equals the upstream text
of a current source string after the rename rule below, and in exactly those
messages
  * rewrites <source> to the current source text, and
  * applies the same rule to the <translation> text(s).
Nothing else in the files is touched (no lupdate rewrite). bitcoin_en.xlf, which
lists the same sources, gets the same source rewrite.

Rule (in this order, whole words only, never "Bitcoin Core"):
  bitcoin:// -> sha256coin://   bitcoin: -> sha256coin:
  bitcoin-wallet/-cli/-tx/-util/-qt/-gui/-node/-chainstate, bitcoind -> sha256coin-..., sha256coind
  bitcoins / BITCOINS -> SHA256Coins / SHA256COINS
  BITCOIN -> SHA256COIN   Bitcoin / bitcoin -> SHA256Coin
"Whole word": not adjacent to an ASCII letter or digit. Inflected or attached forms
(Bitcoinu, bitcoinové, %1Bitcoin) are left alone.

If translations are ever re-imported from upstream, run this script again.

  ts-rename-sources.py --check   report only (exit 1 if messages would change)
  ts-rename-sources.py --write   rewrite the files

Needs Qt's lupdate (used on a scratch copy to learn the current source strings).
"""
import argparse
import html
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TOP = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], check=True,
                          capture_output=True, text=True).stdout.strip())
LOCALE = TOP / "src/qt/locale"

# "Whole word" means: not adjacent to an ASCII letter or digit, so the word still matches
# next to CJK text ("Bitcoin网络") but not inside inflected forms ("Bitcoinu", "bitcoinové").
L, R = r"(?<![A-Za-z0-9])", r"(?![A-Za-z0-9])"
PROGRAMS = "wallet|cli|tx|util|qt|gui|node|chainstate"
RULES = (
    (L + r"bitcoin://", "sha256coin://"),
    (L + r"bitcoin:", "sha256coin:"),
    (L + rf"bitcoin-({PROGRAMS})" + R, r"sha256coin-\1"),
    (L + r"bitcoind" + R, "sha256coind"),
    (L + r"BITCOINS" + R, "SHA256COINS"),
    (L + r"[Bb]itcoins" + R, "SHA256Coins"),
    (L + r"BITCOIN" + R, "SHA256COIN"),
    (L + r"[Bb]itcoin" + R + r"(?! Core)", "SHA256Coin"),
)


def rename(text):
    for pattern, repl in RULES:
        text = re.sub(pattern, repl, text)
    return text


MESSAGE = re.compile(r"<message[^>]*>.*?</message>", re.S)
CONTEXT = re.compile(r"<context>.*?</context>", re.S)
SOURCE = re.compile(r"(<source[^>]*>)(.*?)(</source>)", re.S)
TRANSLATION = re.compile(r"(<(?:translation|numerusform)[^>]*>)(.*?)(</(?:translation|numerusform)>)", re.S)
FORMAT = re.compile(r"%\d+|%n|&lt;/?[a-zA-Z][^&]*?&gt;")


def find_tool(name):
    import shutil
    for cand in (shutil.which(name), shutil.which(name + "-qt6"), f"/usr/lib/qt6/bin/{name}"):
        if cand and Path(cand).exists():
            return cand
    sys.exit(f"{name} not found (Qt tools: apt install qt6-l10n-tools)")


def current_sources():
    """(context, source) pairs of the code now, from lupdate on a scratch file."""
    import xml.etree.ElementTree as ET
    src = [str(p) for p in sorted((TOP / "src/qt/forms").glob("*.ui"))]
    src += [str(p) for pat in ("*.cpp", "*.h", "*.mm") for p in sorted((TOP / "src/qt").glob(pat))]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "current.ts"
        subprocess.run([find_tool("lupdate"), "-no-obsolete", "-I", str(TOP / "src"), "-locations", "none", *src,
                        "-ts", str(out)], check=True, capture_output=True, cwd=TOP)
        root = ET.parse(out).getroot()
    return {(c.findtext("name"), m.findtext("source") or "") for c in root.findall("context") for m in c.findall("message")}


def process(text, current, stats):
    """Rewrite one .ts/.xlf text; stats collects changed messages and unchanged candidates."""
    def fix_context(cm):
        block = cm.group(0)
        name = html.unescape(re.search(r"<name>(.*?)</name>", block, re.S).group(1))

        def fix_message(mm):
            msg = mm.group(0)
            raw_old = SOURCE.search(msg).group(2)
            old = html.unescape(raw_old)
            new = rename(old)
            if new != old and (name, new) in current and (name, old) not in current:
                pass                                        # stale source: re-attach it
            elif (name, old) in current and re.search(r"(?i)sha256coin", old):
                new = old                                   # source already current: normalise the translation
            else:
                return msg
            def fix_tr(tm):
                before = tm.group(2)
                after = rename(before)       # on the raw (escaped) text: entities stay as they are
                if FORMAT.findall(before) != FORMAT.findall(after):
                    stats["format_mismatch"].append((name, old))
                return tm.group(1) + after + tm.group(3)
            msg2 = SOURCE.sub(lambda s: s.group(1) + (rename(raw_old) if new != old else raw_old) + s.group(3), msg, count=1)
            head, sep, tail = msg2.partition("</source>")
            tail = TRANSLATION.sub(fix_tr, tail)
            stats["messages"].append((name, old))
            stats["pairs"][old] = new
            if re.search(r"(?i)bitcoin", re.sub(r"Bitcoin Core", "", "".join(m.group(2) for m in TRANSLATION.finditer(tail)))):
                stats["left"].append((name, old))
            return head + sep + tail
        return MESSAGE.sub(fix_message, block)
    return CONTEXT.sub(fix_context, text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    args = ap.parse_args()
    current = current_sources()
    total = 0
    pairs = {}
    for path in sorted(LOCALE.glob("bitcoin_*.ts")):
        text = path.read_text(encoding="utf-8")
        stats = {"messages": [], "left": [], "format_mismatch": [], "pairs": pairs}
        new = process(text, current, stats)
        if stats["format_mismatch"]:
            sys.exit(f"{path.name}: placeholders/tags differ for {stats['format_mismatch']}")
        total += len(stats["messages"])
        if stats["left"]:
            print(f"{path.name}: translation still mentions bitcoin in {len(stats['left'])} message(s) (inflected form?)")
        if args.write and new != text:
            path.write_text(new, encoding="utf-8")
        if stats["messages"]:
            print(f"{path.name}: {len(stats['messages'])} message(s)")
    # bitcoin_en.xlf (generated from bitcoin_en.ts by `translate`) lists the same sources
    for path in sorted(LOCALE.glob("bitcoin_*.xlf")):
        text = path.read_text(encoding="utf-8")
        new = SOURCE.sub(lambda m: m.group(1) + (rename(m.group(2)) if html.unescape(m.group(2)) in pairs else m.group(2))
                     + m.group(3), text)
        if args.write and new != text:
            path.write_text(new, encoding="utf-8")
        print(f"{path.name}: {sum(1 for m in SOURCE.finditer(text) if html.unescape(m.group(2)) in pairs)} source(s)")
    print("messages touched:", total)
    return 1 if (args.check and total) else 0


if __name__ == "__main__":
    sys.exit(main())
