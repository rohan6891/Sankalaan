"""errors.py — Workspace service errors (mapped to HTTP codes by the API)."""


class WorkspaceError(Exception):
    """Base class for workspace errors."""


class SessionNotFoundError(WorkspaceError):
    def __init__(self, session_id: str) -> None:
        super().__init__(f"Session '{session_id}' not found")


class VersionNotFoundError(WorkspaceError):
    def __init__(self, version_id: str) -> None:
        super().__init__(f"Version '{version_id}' not found")


class ArtifactNotFoundError(WorkspaceError):
    def __init__(self, version_number: int, name: str) -> None:
        super().__init__(f"Version {version_number} has no '{name}' file")


class NoDocumentError(WorkspaceError):
    def __init__(self) -> None:
        super().__init__("This session has no paper yet — upload a file or paste the text first")


class NotAwaitingInputError(WorkspaceError):
    def __init__(self) -> None:
        super().__init__("The agent is not waiting for answers in this session")


class RunInProgressError(WorkspaceError):
    def __init__(self) -> None:
        super().__init__("The agent is already working on this paper — wait for it to finish")
