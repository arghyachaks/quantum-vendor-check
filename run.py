"""Start Quantum Vendor Check:  python run.py   (then open http://localhost:8090)"""
import argparse
import os
from pathlib import Path


def load_env(path: Path) -> None:
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


if __name__ == "__main__":
    load_env(Path(__file__).with_name(".env"))
    ap = argparse.ArgumentParser(description="Quantum Vendor Check")
    ap.add_argument("--host", default=os.environ.get("QVC_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("QVC_PORT", "8090")))
    args = ap.parse_args()
    from qvc.server import serve
    serve(args.host, args.port)
