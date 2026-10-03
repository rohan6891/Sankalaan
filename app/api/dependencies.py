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

from app.config import Settings
from app.container import Container
from app.db.base import BaseDatabaseRepository
from app.documents import DocumentProcessor
from app.formatting import DocumentConverter, DocumentRenderer, LatexCompiler
from app.journals import JournalCatalog
from app.services.formatting_pipeline import FormattingPipeline
from app.storage.base import BaseArtifactStorage
from app.validation import FormattingValidator


def get_container(conn: HTTPConnection) -> Container:
    return conn.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


def get_settings_dep(container: ContainerDep) -> Settings:
    return container.settings


def get_db(container: ContainerDep) -> BaseDatabaseRepository:
    return container.repository


def get_storage(container: ContainerDep) -> BaseArtifactStorage:
    return container.storage


def get_journals(container: ContainerDep) -> JournalCatalog:
    return container.journals


def get_documents(container: ContainerDep) -> DocumentProcessor:
    return container.documents


def get_renderer(container: ContainerDep) -> DocumentRenderer:
    return container.renderer


def get_compiler(container: ContainerDep) -> LatexCompiler:
    return container.compiler


def get_converter(container: ContainerDep) -> DocumentConverter:
    return container.converter


def get_validator(container: ContainerDep) -> FormattingValidator:
    return container.validator


def get_pipeline(container: ContainerDep) -> FormattingPipeline:
    return container.formatting_pipeline()


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]
DbDep = Annotated[BaseDatabaseRepository, Depends(get_db)]
StorageDep = Annotated[BaseArtifactStorage, Depends(get_storage)]
JournalsDep = Annotated[JournalCatalog, Depends(get_journals)]
DocumentsDep = Annotated[DocumentProcessor, Depends(get_documents)]
RendererDep = Annotated[DocumentRenderer, Depends(get_renderer)]
CompilerDep = Annotated[LatexCompiler, Depends(get_compiler)]
ConverterDep = Annotated[DocumentConverter, Depends(get_converter)]
ValidatorDep = Annotated[FormattingValidator, Depends(get_validator)]
PipelineDep = Annotated[FormattingPipeline, Depends(get_pipeline)]
