# Journal profiles

Each `*.yaml` file here (sub-folders allowed) is **one layer** of journal rules.
Layers are merged into the final `JournalRequirements`:

```
base.yaml → publisher (ieee.yaml …) → journal (optional) → article type → user overrides
```

## Merge rules
- maps merge key by key; anything else (incl. lists) is **replaced** by the more specific layer
- `key+: [...]` **appends** to the inherited list (e.g. `guidance+:` adds a line)
- `base.yaml` is the only place defaults exist — every field must be defined there

## Add a specific journal (example)

Create `journals/elsevier/my-journal.yaml`:

```yaml
id: my-journal                 # unique; used by the API and the selector
name: My Journal
publisher: Elsevier
extends: elsevier              # inherit the publisher layer
version: "2026.10"
description: One line shown in the journal selector.
source_url: https://…/guide-for-authors   # where the rules come from

requirements:                  # ONLY what differs from the publisher
  front_matter:
    abstract: { max_words: 200 }
  limits:
    max_pages: 30
  guidance+:
    - Graphical abstract is encouraged.

article_types:                 # optional: refine/add article types
  research:
    requirements:
      limits: { max_words: 8000 }
```

Restart the backend: profiles are validated at startup (`journals.validate_on_startup`),
so a typo or an invalid value fails immediately with the file name in the error.
