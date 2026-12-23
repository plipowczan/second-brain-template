## MODIFIED Requirements

### Requirement: Rendered files are not written during adoption

Adoption SHALL NOT write `CLAUDE.md`, `AGENTS.md` or `content/WRITING_STYLE.md`. For each
of them it SHALL compare the local file with a rendering of R's template from the render
inputs: `.kb-onboard.json`, or the values passed with `--values` when the base has none.
When they are equal, the stamp SHALL record the file's output hash. Otherwise, or when
there are no render inputs, the stamp SHALL record `null`. The difference to a rendering
of the new source SHALL be shown as a proposal. Without render inputs, the dry run SHALL
list the keys that R's templates and the source's need; when R is the source's version, it
SHALL say that taking a proposal needs the following upgrade to be planned with
`--rerender`.

#### Scenario: Untouched rendered file
- **WHEN** an adopted instance's `AGENTS.md` equals the rendering of R's `AGENTS.template.md`
- **THEN** the stamp records its output hash, and a later upgrade may re-render it on request

#### Scenario: Hand-edited rendered file
- **WHEN** an adopted instance's `AGENTS.md` differs from that rendering
- **THEN** `AGENTS.md` is unchanged, the stamp records `null` for its output hash (not provably untouched), and later upgrades show a proposal for it, which the owner can take whole in the decisions

#### Scenario: Values passed to an adoption
- **WHEN** a base without `.kb-onboard.json` is adopted with `--values`, and its `AGENTS.md` equals the rendering of R's `AGENTS.template.md` with those values
- **THEN** the stamp records the output hash of `AGENTS.md`, every file in the base is byte-identical to before the dry run, and `apply` saves the values to `.kb-onboard.json`

#### Scenario: Keys of both releases
- **WHEN** a base without `.kb-onboard.json` is adopted, and R's template for a file uses a key that the source's template does not
- **THEN** the dry run lists that key too, so that one values file serves the adoption and the upgrade that follows

#### Scenario: Adoption onto the source's version
- **WHEN** a base without `.kb-onboard.json` is adopted and R is the source's version
- **THEN** the warning says to take the proposals in the upgrade that follows, planned with `--rerender`
