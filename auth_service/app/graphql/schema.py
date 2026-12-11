import strawberry
from graphql import GraphQLError
from strawberry.extensions import MaskErrors
from strawberry.fastapi import GraphQLRouter
from strawberry.subscriptions import GRAPHQL_TRANSPORT_WS_PROTOCOL, GRAPHQL_WS_PROTOCOL

from app.core.config import settings
from app.graphql.context import get_context
from app.graphql.mutations import Mutation
from app.graphql.queries import Query
from app.graphql.subscriptions import Subscription


def _mask(error: GraphQLError) -> bool:
    """Hide unexpected exceptions; AppError / validation errors stay visible."""
    orig = error.original_error
    return orig is not None and not isinstance(orig, GraphQLError)


schema = strawberry.Schema(Query, Mutation, Subscription, extensions=[MaskErrors(should_mask_error=_mask)])

graphql_router = GraphQLRouter(
    schema,
    context_getter=get_context,
    graphql_ide="graphiql" if settings.DEBUG else None,
    subscription_protocols=[GRAPHQL_TRANSPORT_WS_PROTOCOL, GRAPHQL_WS_PROTOCOL],
)
