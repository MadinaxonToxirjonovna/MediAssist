"""
Single entry point for the Diabetes Predictor.

Why this exists:
- On Windows + Python 3.14, `uvicorn ... --reload` from the CLI tries to spawn
  a worker process via multiprocessing and trips `_check_not_importing_main()`.
  Launching uvicorn from a script that is properly guarded with
  `if __name__ == "__main__":` sidesteps that.
- It also trains the model on first run if the artifacts are missing, so
  newcomers don't have to remember the separate training step.

Usage:
    python run.py            # start server (no reload)
    python run.py --reload   # start with auto-reload
    python run.py --train    # force a retrain before starting
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

MODEL_PATH = ROOT / "ml_model" / "diabetes_model.pkl"
SCALER_PATH = ROOT / "ml_model" / "scaler.pkl"


def _train() -> None:
    from ml_model.train_model import main as train_main

    train_main()


def ensure_model(force: bool = False) -> None:
    """Make sure a usable model exists.

    Trains when:
      - force=True, or
      - the .pkl artifacts are missing, or
      - the artifacts exist but fail to load (e.g. they were trained with a
        different scikit-learn version on another PC). This makes the project
        portable: ship it without the .pkl files (or with them) and it will
        always end up with a model that loads on THIS machine.
    """
    if force:
        print("[run] --train requested; retraining model.")
        _train()
        return

    if MODEL_PATH.exists() and SCALER_PATH.exists():
        try:
            import joblib

            joblib.load(MODEL_PATH)
            joblib.load(SCALER_PATH)
            return  # artifacts load fine on this machine
        except Exception as exc:  # noqa: BLE001
            print(f"[run] Bundled model failed to load ({exc}); retraining for this PC.")
    else:
        print("[run] Model artifacts missing; training now (one-time, ~10s).")

    _train()


def _open_browser_when_ready(host: str, port: int) -> None:
    """Open the default browser shortly after the server starts."""
    import threading
    import time
    import webbrowser

    shown_host = "127.0.0.1" if host in ("0.0.0.0", "", "::") else host
    url = f"http://{shown_host}:{port}/"

    def _worker() -> None:
        time.sleep(2.5)
        try:
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass

    threading.Thread(target=_worker, daemon=True).start()


def main() -> int:
    parser = argparse.ArgumentParser(description="Diabetes Predictor launcher")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Enable hot-reload (dev only; may misbehave on Python 3.14 + Windows).",
    )
    parser.add_argument(
        "--train",
        action="store_true",
        help="Force retrain the model before starting the server.",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Open the app in the default browser once the server is up.",
    )
    args = parser.parse_args()

    ensure_model(force=args.train)

    if args.open:
        _open_browser_when_ready(args.host, args.port)

    import uvicorn

    print(f"[run] Open http://{args.host}:{args.port}/ in your browser.")
    uvicorn.run(
        "backend.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        # On Windows reload uses multiprocessing under the hood; the guard
        # below is what makes that safe on Python 3.14.
        reload_dirs=[str(ROOT / "backend"), str(ROOT / "ml_model")] if args.reload else None,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
