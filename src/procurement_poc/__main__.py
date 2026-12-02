from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from procurement_poc.storage.checkpoint import SQLiteCheckpointer
from procurement_poc.supervisor import ProcurementSupervisor


async def main() -> None:
    parser = argparse.ArgumentParser(description="Run a procurement requirement through the discovered Agent Hub")
    parser.add_argument("requirement", help="Natural-language procurement outcome")
    parser.add_argument("--context-file", type=Path, help="Optional JSON object with request inputs and attached data")
    parser.add_argument("--run-id", help="Thread ID used for LangGraph checkpointing")
    parser.add_argument("--checkpoint", default=".data/checkpoints.sqlite3")
    args = parser.parse_args()

    context = json.loads(args.context_file.read_text()) if args.context_file else {}
    if not isinstance(context, dict):
        raise ValueError("The context file must contain a JSON object")
    supervisor = ProcurementSupervisor(checkpointer=SQLiteCheckpointer(args.checkpoint))
    try:
        result = await supervisor.handle(args.requirement, context=context, run_id=args.run_id)
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    finally:
        supervisor.close()


if __name__ == "__main__":
    asyncio.run(main())
