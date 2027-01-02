# fix-refactor-links-lead-elsewhere

After `/b:refactor` every link leads to the note it led to before: `rename` adds the folder where two notes now share a name, `relink` changes the links to one note and not to its namesake, links in tables (`[[Old\|alias]]`) are repaired too, and a new name that a link cannot hold (`# ^ | [ ]`) is refused; merged in PR #78 and released in 0.9.1
