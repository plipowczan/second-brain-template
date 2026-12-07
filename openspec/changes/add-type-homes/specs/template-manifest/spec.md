## MODIFIED Requirements

### Requirement: Seeded files belong to the instance

The seeded class SHALL contain `content/**`, `README.md` and `schema.yml`. The upgrade
plan SHALL NOT create, change or delete seeded files. When the new version changes or
adds seeded files, the dry run SHALL list them as information only. The one write
outside the plan is the declaration in `schema.yml` that brain-upgrade offers a base
without one, written only on the owner's yes and in a commit of its own.

#### Scenario: Starter template changed upstream
- **WHEN** the new version changes `content/templates/book.md`
- **THEN** the instance's copy stays as it is, and the dry run lists the change as information

#### Scenario: Template README changed upstream
- **WHEN** the new version changes `README.md`
- **THEN** the instance's `README.md` stays as it is, no question is asked, and the dry run lists the change as information

#### Scenario: New starter file upstream
- **WHEN** the new version adds a file under `content/`
- **THEN** brain-upgrade does not create it in the instance, and the dry run lists it as information

#### Scenario: Default declaration changed upstream
- **WHEN** the new version adds a type to the template's `schema.yml`
- **THEN** the instance's `schema.yml` stays as it is, and the dry run lists the change as information
