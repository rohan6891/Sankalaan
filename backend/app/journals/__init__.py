"""
Journal requirements — layered, data-driven journal profiles.

Downstream code should only need:
    JournalCatalog        (list journals / resolve requirements)
    JournalRequirements   (the resolved rules contract)
"""

from app.journals.catalog import JournalCatalog
from app.journals.models import JournalRequirements, JournalSummary

__all__ = ["JournalCatalog", "JournalRequirements", "JournalSummary"]
