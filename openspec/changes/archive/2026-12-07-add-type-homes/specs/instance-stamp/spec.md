## MODIFIED Requirements

### Requirement: Hashes record what the template shipped, not local content

For each owned file, the stamp SHALL record the hash of the file as shipped by the
template version it names. It SHALL do so even when the owner kept a local version of
that file.

#### Scenario: A kept local edit stays visible
- **WHEN** the owner keeps a locally edited `.gitignore` during an upgrade
- **THEN** the stamp records the new template's hash for `.gitignore`, and the next upgrade still reports the file as locally edited
