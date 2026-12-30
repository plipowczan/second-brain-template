# tighten-source-and-privacy-checks

Closes the places where a script trusted what it was only given: an update source that is a clone or a folder, a `--base` for an adoption, the current folder when a program is started, links in a selection of notes to export, and headers that cannot be read safely. The operation log no longer writes note paths unmasked when its privacy check cannot run; merged in PR #68, for release 0.9.0
