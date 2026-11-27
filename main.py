from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from strawberry.fastapi import GraphQLRouter

from . import db
from .schema import context_getter, schema

GRAPHIQL_ASSETS = Path(__file__).with_name("graphiql")


class LocalGraphQLRouter(GraphQLRouter):
    @property
    def graphql_ide_html(self) -> str:
        return (GRAPHIQL_ASSETS / "index.html").read_text(encoding="utf-8")


@asynccontextmanager
async def lifespan(app):
    await db.init_db()
    try:
        yield
    finally:
        await db.engine.dispose()


app = FastAPI(title="Сервис доставки еды", lifespan=lifespan)
app.mount("/graphiql-assets", StaticFiles(directory=GRAPHIQL_ASSETS), name="graphiql-assets")
app.include_router(LocalGraphQLRouter(schema, graphql_ide="graphiql", context_getter=context_getter),
                   prefix="/graphql")
