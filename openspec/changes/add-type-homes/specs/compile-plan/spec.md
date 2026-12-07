## ADDED Requirements

### Requirement: Compile presents its target before writing

After it has read the notes it draws on and before it writes any note, index or log row,
brain-compile SHALL send one message that names the article's title, its type, the
folder it will be written to (taken from the declaration in `schema.yml`, or the topic
folder when the type declares none), the notes it draws on and the number of
contradictions it will mark, and SHALL wait for the reply. It SHALL write as the owner
confirmed or corrected the title, type or folder.

#### Scenario: Owner confirms
- **WHEN** the user runs `/b:compile` on a topic and replies OK to the message
- **THEN** the article is written to the folder the message named, with the type it named

#### Scenario: Owner corrects the folder
- **WHEN** the owner replies with another folder
- **THEN** the article is written to that folder and nowhere else

### Requirement: Compile writes nothing without a reply

When the owner cancels, or when nobody can reply in the session, brain-compile SHALL
write no note, change no index and append no log row.

#### Scenario: Owner cancels
- **WHEN** the owner replies "cancel" to the compile message
- **THEN** no file under `content/` has changed and the operation log has no new row
