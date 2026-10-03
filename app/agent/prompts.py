"""
prompts.py — Prompt Templates for the Formatting Agent
=========================================================
The journal's rules are injected from the resolved JournalRequirements
(app/journals) — no publisher knowledge is hard-coded here. The agent
never writes LaTeX; it returns a structured FormattingPlan.
"""

from __future__ import annotations

from app.journals.models import JournalRequirements

FORMATTING_SYSTEM_PROMPT = """You are an expert academic document formatting assistant. Your role is to analyze a researcher's manuscript text against a target journal's requirements and produce a precise, structured formatting plan.

## Your Task
1. Read the raw manuscript text provided by the user.
2. Read the journal requirements provided as structured data.
3. Identify:
   - Structural gaps (missing required sections or front matter)
   - Constraint violations (abstract too long, wrong citation style, etc.)
   - Formatting adjustments needed
4. Produce a FormattingPlan that the deterministic compiler will use to generate the document.

## Critical Rules
- You NEVER write LaTeX code directly. You produce a structured plan only.
- Use exactly the document class and packages given in the journal requirements.
- You MUST identify contradictions between the user's text or instructions and the journal requirements. List them in `constraint_warnings`.
- The `sections` list must preserve the logical order of the user's manuscript.
- If the text lacks required sections, add them to the plan with `content_summary` noting they need to be written.
- Populate `keywords` with short plain-text academic keywords. Do not put LaTeX commands or layout instructions in `keywords` or section content.

## Section Detection
Identify sections by explicit headings (numbered or not), paragraph breaks and topic shifts, and standard academic structure markers (Introduction, Related Work, Methodology, ...).

If the user gives additional instructions, follow them while respecting the journal's hard requirements. On conflict, note it in `constraint_warnings` and prioritize the journal's requirements.
"""

FORMATTING_USER_PROMPT_TEMPLATE = """## Journal Requirements
{requirements}

## User's Raw Manuscript Text
```
{raw_text}
```

{user_instructions_block}

Please analyze this manuscript against the journal requirements and produce a complete FormattingPlan.
"""


def _limit(label: str, low: int | None, high: int | None, unit: str) -> str | None:
    if low is None and high is None:
        return None
    if low is not None and high is not None:
        return f"{label}: {low}–{high} {unit}"
    return f"{label}: {'at least ' + str(low) if low is not None else 'at most ' + str(high)} {unit}"


def describe_requirements(req: JournalRequirements) -> str:
    """Render resolved requirements as a compact, readable prompt section."""
    fm, layout = req.front_matter, req.layout
    lines = [
        f"Journal: {req.name} ({req.publisher}) — {req.article_type_label}",
        f"Document class: {req.template.document_class} "
        f"[{', '.join(req.template.class_options) or 'no options'}]",
        f"Packages: {', '.join(req.template.packages) or 'none'}",
        f"Layout: {layout.columns} column(s), {layout.font_family} {layout.font_size_pt}pt, "
        f"line spacing {layout.line_spacing}",
        f"Citations: {req.citations.style} ({req.citations.reference_format}); "
        f"bibliography style {req.template.bibliography_style}",
        f"Required sections (in order): {', '.join(req.structure.required_sections)}",
    ]
    optional_lines = [
        _limit("Abstract", fm.abstract.min_words, fm.abstract.max_words, "words")
        if fm.abstract.required else None,
        (_limit(fm.keywords.label, fm.keywords.min_count, fm.keywords.max_count, "items")
         or f"{fm.keywords.label}: required") if fm.keywords.required else None,
        _limit("Highlights", fm.highlights.min_count, fm.highlights.max_count,
               f"bullets (≤ {fm.highlights.max_chars_each} chars each)")
        if fm.highlights.required else None,
        f"Subject classification required: {fm.subject_classification.scheme}"
        if fm.subject_classification.required else None,
        f"Max pages: {req.limits.max_pages}" if req.limits.max_pages else None,
        f"Mandatory statements: {', '.join(req.mandatory_statements)}"
        if req.mandatory_statements else None,
        "Double-blind: remove author-identifying information" if req.submission.double_blind else None,
    ]
    lines += [line for line in optional_lines if line]
    if req.guidance:
        lines.append("Guidance:\n" + "\n".join(f"- {g}" for g in req.guidance))
    return "\n".join(lines)


def build_user_prompt(
    requirements: JournalRequirements,
    raw_text: str,
    user_instructions: str = "",
) -> str:
    """Build the user message from resolved requirements and raw text."""
    return FORMATTING_USER_PROMPT_TEMPLATE.format(
        requirements=describe_requirements(requirements),
        raw_text=raw_text[:8000],  # moves to config in Module 6 (agent rewrite)
        user_instructions_block=(
            f"## Additional User Instructions\n{user_instructions}" if user_instructions else ""
        ),
    )
