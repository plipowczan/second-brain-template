# fix-refactor-new-name-path

`/b:refactor` takes a new name as the name of a file, not as a path: `rename` refuses `/`, `\` and `:` in it, and `relink` refuses `/` and `\`, on every system and with nothing changed
