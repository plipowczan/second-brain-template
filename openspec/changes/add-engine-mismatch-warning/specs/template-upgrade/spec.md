## ADDED Requirements

### Requirement: The dry run warns when its engine is not the source's own

`plan` SHALL compare the files of the engine that runs it (its modules, tests aside) with
the same paths in the source, in an upgrade and in an adoption, and SHALL warn, naming
each engine file that differs from the source's or that the source does not ship. Line
endings SHALL NOT count. The warning SHALL NOT change the plan, whether it is up to date,
or the exit code.

#### Scenario: The source's own engine
- **WHEN** `plan` runs the engine whose files equal the ones the source ships
- **THEN** the plan has no warning about its engine

#### Scenario: A changed and a missing engine file
- **WHEN** the source's `planner.py` differs from the running engine's and the source does not ship `sources.py`
- **THEN** a warning names `planner.py` as differing from the source's and `sources.py` as not in the source, and says to run the `upgrade.py` that `fetch` names for this source
- **AND** apart from the engine's own files, the actions, the instruction files, the other warnings and whether the plan is up to date are the ones the source's own engine plans

#### Scenario: A tag moved after fetch
- **WHEN** the engine was taken from the tag `v0.3.0` of a clone, and the tag then moved to a commit whose `upgrade.py` differs
- **THEN** `plan --source <clone> --to 0.3.0` warns that `upgrade.py` differs from the source's

#### Scenario: Line endings only
- **WHEN** the source's engine files equal the running engine's except that they use CRLF
- **THEN** the plan has no warning about its engine

#### Scenario: A source without an engine
- **WHEN** the source ships no file of the engine, and the plan is up to date
- **THEN** the warning says that the source ships no engine, and the summary prints it before the "Up to date" line

#### Scenario: An adoption
- **WHEN** `plan --adopt` runs an engine that is not the source's own
- **THEN** the warning compares the engine with the source, not with the release the base is aligned with, and the adoption plan is the same as without the check
