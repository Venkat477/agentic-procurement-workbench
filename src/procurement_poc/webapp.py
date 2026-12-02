"""Command entry point for the local Agentic Procurement Workbench server."""
from __future__ import annotations

import argparse
from http.server import ThreadingHTTPServer
from procurement_poc.storage.checkpoint import SQLiteCheckpointer
from procurement_poc.supervisor import ProcurementSupervisor
from procurement_poc.runtime_identity import BUILD_ID
from procurement_poc.server.runtime import AsyncLoopRuntime
from procurement_poc.server.http import handler_for, _resume_decision, WEB_ROOT


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the procurement chat PoC")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--checkpoint", default=".data/checkpoints.sqlite3")
    args = parser.parse_args()
    supervisor = ProcurementSupervisor(checkpointer=SQLiteCheckpointer(args.checkpoint))
    async_runtime = AsyncLoopRuntime()
    try:
        server = ThreadingHTTPServer((args.host, args.port), handler_for(supervisor, async_runtime))
    except Exception:
        supervisor.close()
        async_runtime.close()
        raise
    print(f"Procurement chat PoC running at http://{args.host}:{args.port} (build {BUILD_ID})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping procurement chat PoC")
    finally:
        server.server_close()
        supervisor.close()
        async_runtime.close()


if __name__ == "__main__":
    main()
