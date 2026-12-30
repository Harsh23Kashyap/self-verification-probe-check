"""Run one command and keep a gzip receipt of it: python receipt.py <receipt.json.gz> -- <command ...>."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "toolkit"))
from prt import integrity  # noqa: E402

if __name__ == "__main__":
    out, cmd = sys.argv[1], sys.argv[sys.argv.index("--") + 1:]
    rec = integrity.run_with_receipt(cmd, out, timeout=6 * 3600)
    sys.stdout.write(rec["stdout"][-4000:])
    sys.stderr.write(rec["stderr"][-4000:])
    sys.exit(0 if rec["returncode"] == 0 else 1)
