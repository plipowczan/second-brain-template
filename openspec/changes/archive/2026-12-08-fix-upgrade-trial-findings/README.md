# fix-upgrade-trial-findings

Four weaknesses of the upgrade mechanism found by a trial adoption of a base created before 0.1.0, using a local clone as the source: `fetch` names the engine in the clone's working tree instead of the tag it read; `fetch` reports no tag for a clone; a base without `.kb-onboard.json` is not told which instruction files lag behind or how to refresh them; graft's `/graft/` line is excluded by the manifest but missing from the template's `.gitignore`; merged in PR #42 and released in 0.6.1
