"""Run the already built application on localhost."""

from pathlib import Path
import os
import uvicorn

if __name__ == "__main__":
    if not (Path(__file__).parent / "dist/index.html").exists():
        raise SystemExit("请先执行 npm ci 和 npm run build")
    uvicorn.run(
        "server.main:app",
        host="127.0.0.1",
        port=int(os.getenv("PORT", "8765")),
        access_log=False,
    )
