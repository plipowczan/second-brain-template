# fix-refactor-new-name-path

`/b:refactor` takes the new name of a note as the name of a file, not as a path: `rename` refuses `/`, `\` and `:` in it, on every system and with nothing changed. `relink` points links to exactly one note: it takes the path of a note that exists, and refuses a name that several notes have; merged in PR #76 and released in 0.9.1
