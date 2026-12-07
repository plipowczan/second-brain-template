## ADDED Requirements

### Requirement: The plan says where each new note goes

For every note it will create, the plan SHALL name the folder it will be written to and
its type, both taken from the declaration in `schema.yml`. The owner SHALL be able to
correct the folder or the type in the one reply the plan asks for, and brain-ingest SHALL
write the note where the reply puts it. Notes the plan only adds to SHALL keep their
place. When the base has no format-2 declaration, the plan SHALL say so and that the
folder is the agent's choice.

#### Scenario: Plan entry with a new tool note
- **WHEN** a source leads to a new `tool` note in the `AI` topic, and `tool.md` maps to `TOOLS`
- **THEN** the plan's `Create` line shows the note with `AI/TOOLS/` and `tool`

#### Scenario: Base without a declaration
- **WHEN** `schema.yml` has no `format: 2`
- **THEN** the plan says that the base declares no folders for its types and that the folders it shows are the agent's choice

#### Scenario: The owner moves a note in the reply
- **WHEN** the owner replies that the new note belongs in `DEV/TOOLS/`
- **THEN** brain-ingest writes it to `content/DEV/TOOLS/` and nowhere else
