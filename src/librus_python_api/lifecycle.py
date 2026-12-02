"""Joined resource ownership even when callers cancel repeatedly."""

import asyncio


async def join_owned[T](future: asyncio.Future[T]) -> bool:
    """Join without forwarding cancellation; return whether joining was canceled.

    Cleanup must finish before resource/admission slots can be reused. This helper
    is only for already-owned work, never for ordinary uncancelable operations.
    """
    interrupted = False
    while not future.done():
        try:
            # Why: wait(), unlike shield(), leaves owned work and handled errors alone.
            await asyncio.wait((future,))
        except asyncio.CancelledError:
            interrupted = True
        except Exception:
            break
    if not future.cancelled():
        future.exception()
    return interrupted
