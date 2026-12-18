"""Manual check of the VR foraging protocol: connect, ask before Start, then before Stop.

Run it against the real workflow on the rig, with the workflow open:

    uv run scripts/protocol_check.py [--address zmq://localhost]
"""

import argparse
import asyncio

from aind_behavior_vr_foraging.protocol import VrForagingProtocol, StartTimedOut
from sprig import connect, run


async def confirm(question: str) -> bool:
    # input() runs in a thread so the client's heartbeats keep running meanwhile
    return (await asyncio.to_thread(input, f"{question} [y/N] ")).strip().lower() == "y"


async def call(client, operation) -> None:
    reply = await client.invoke(operation, operation.request())
    if reply.error is None:
        print(f"{operation.name}: ok")
    else:
        print(
            f"{operation.name}: {reply.error.code} {reply.error.data or ''} - {reply.error.message}"
        )
        if isinstance(reply.declared, StartTimedOut):
            print(
                "The workflow may still be starting: check its window before retrying."
            )


async def main(address: str) -> None:
    try:
        client = await connect(address, VrForagingProtocol)
    except TimeoutError:
        raise SystemExit(
            f"No reply from {address} in 10 s: is the workflow running?"
        ) from None
    async with client:
        client.timeout = 120  # longer than the 60 s start wait
        print(client.manifest.protocol, client.manifest.version)
        for operation in (VrForagingProtocol.start, VrForagingProtocol.stop):
            if await confirm(f"Send {operation.name}?"):
                await call(client, operation)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--address", default="zmq://localhost")
    run(main(parser.parse_args().address))
