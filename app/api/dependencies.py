"""
dependencies.py — FastAPI Dependency Accessors
=================================================
Thin adapters from the HTTP/WebSocket layer to the Container held in
`app.state.container`. No construction logic and no global state here —
wiring lives in app/container.py.

`HTTPConnection` is used (not `Request`) so the same dependencies work
for both REST and WebSocket endpoints.
"""

from typing import Annotated

from fastapi import Depends
from starlette.requests import HTTPConnection

from app.agent.formatting_agent import FormattingAgentService
from app.compiler.engine import CompilationEngine
from app.config import Settings
from app.container import Container
from app.db.base import BaseDatabaseRepository
from app.documents import DocumentProcessor
from app.journals import JournalCatalog
from app.storage.base import BaseArtifactStorage


def get_container(conn: HTTPConnection) -> Container:
    return conn.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


def get_settings_dep(container: ContainerDep) -> Settings:
    return container.settings


def get_db(container: ContainerDep) -> BaseDatabaseRepository:
    return container.repository


def get_storage(container: ContainerDep) -> BaseArtifactStorage:
    return container.storage


def get_formatting_agent(container: ContainerDep) -> FormattingAgentService:
    return container.formatting_agent()


def get_compiler(container: ContainerDep) -> CompilationEngine:
    return container.compiler


def get_journals(container: ContainerDep) -> JournalCatalog:
    return container.journals


def get_documents(container: ContainerDep) -> DocumentProcessor:
    return container.documents


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]
DbDep = Annotated[BaseDatabaseRepository, Depends(get_db)]
StorageDep = Annotated[BaseArtifactStorage, Depends(get_storage)]
AgentDep = Annotated[FormattingAgentService, Depends(get_formatting_agent)]
CompilerDep = Annotated[CompilationEngine, Depends(get_compiler)]
JournalsDep = Annotated[JournalCatalog, Depends(get_journals)]
DocumentsDep = Annotated[DocumentProcessor, Depends(get_documents)]
