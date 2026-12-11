from strawberry.fastapi import BaseContext


class Context(BaseContext):
    """info.context.request / .response are filled in by strawberry."""


async def get_context() -> Context:
    return Context()
