## MODIFIED Requirements

### Requirement: Private terms never reach the log

`oplog.py` SHALL check every path against the "Always cut" terms of `content/_privacy.md`
and `content/_privacy.local.md`, read through `brain-export/scripts/privacy_sweep.py`,
and SHALL write a matching path segment as `[private]`. When that script cannot be loaded, it
SHALL say so on stderr and SHALL write every path as `[private]` and every slug as `private`,
unless no privacy file has a list item outside an HTML comment.

#### Scenario: Folder named after a client
- **WHEN** `_privacy.local.md` lists `Acme Labs` and a note lives in `CLIENTS/acme-labs/`
- **THEN** the row shows `CLIENTS/[private]/…` for that note

#### Scenario: The privacy script is missing
- **WHEN** `_privacy.local.md` lists a term and `privacy_sweep.py` cannot be loaded
- **THEN** the row has its time, operation and counts, `[private]` for the notes, `slug` prints `private`, and stderr names the script

#### Scenario: Nothing to protect
- **WHEN** `privacy_sweep.py` cannot be loaded, and the privacy files are missing or hold only commented-out examples
- **THEN** the row has the paths as they are, and stderr names the script

#### Scenario: A privacy file that cannot be read
- **WHEN** a privacy file exists and is not valid UTF-8, with or without `privacy_sweep.py`
- **THEN** the command fails and nothing is written
