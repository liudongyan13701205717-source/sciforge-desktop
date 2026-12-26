"""sciforge-sidecar.exe 入口（PyInstaller 冻结态）。

复用 sidecar.Handler；冻结态下 core/gui/sessions 已打进 PYZ，manifest 从
_internal/gui/web/tools_manifest.json 读取（tool_registry._resource_root 已处理）。
"""
from __future__ import annotations

import sys


def main() -> int:
    import sidecar

    port = 8791
    for i, a in enumerate(sys.argv):
        if a == "--port" and i + 1 < len(sys.argv):
            port = int(sys.argv[i + 1])
    from http.server import HTTPServer

    srv = HTTPServer(("127.0.0.1", port), sidecar.Handler)
    print(f"sciforge sidecar on http://127.0.0.1:{port}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
