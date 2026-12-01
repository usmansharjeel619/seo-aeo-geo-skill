#!/usr/bin/env python3
"""Backward-compatible entry point: `audit.py URL [--max-pages N] [--pages ...] [--out DIR]`.

Version 2 moved everything into `seo.py` (see `seo.py --help`); this wrapper runs `seo.py audit`.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import seo  # noqa: E402

if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    if args and args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    sys.exit(seo.main(["audit"] + args))
