"""Code fixes for main.py that are safe to apply automatically (the build workflow runs this for you).

1. The server address was written out 7 times in main.py although SERVER_BASE already holds it.
   Every copy is replaced by SERVER_BASE + "/path", so the address lives in one place.

Usage:   python3 apply_fixes.py path/to/main.py
It makes main.py.bak first. If something does not look as expected it stops and changes nothing.
"""
import re
import shutil
import sys

HOST = "https://jarvis-ai-server-3vuo.onrender.com"
DEFINITION = 'SERVER_BASE = "%s"' % HOST


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
    src = open(path, encoding="utf-8").read()
    if src.count(DEFINITION) != 1:
        print('STOP: expected exactly one line  %s  but found %d. main.py was not changed.' % (DEFINITION, src.count(DEFINITION)))
        return 2
    pattern = re.compile(r'"' + re.escape(HOST) + r'(/[A-Za-z0-9_/\-]+)"')
    found = pattern.findall(src)
    if not found:
        print("Nothing to fix: no copy of the server address is left. Nothing changed.")
        return 0
    fixed = pattern.sub(lambda m: 'SERVER_BASE + "%s"' % m.group(1), src)
    left = fixed.count(HOST)
    if left != 1:                      # only the definition may keep the address
        print("STOP: after the fix %d copies of the address remain (expected 1). main.py was not changed." % left)
        return 2
    shutil.copyfile(path, path + ".bak")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(fixed)
    print("Done. %d copies of the server address replaced by SERVER_BASE. Backup: %s.bak" % (len(found), path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
