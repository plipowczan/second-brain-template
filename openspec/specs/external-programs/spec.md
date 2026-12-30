# external-programs Specification

## Purpose

Defines how the scripts that ship to a base find and start other programs (`git`, `gh`,
`yt-dlp`, `ffmpeg`): from the absolute folders of `PATH`, so that a file in the base is never
started in place of an installed program.

## Requirements

### Requirement: Programs are started from PATH only

A script that ships to a base and starts `git`, `gh`, `yt-dlp` or `ffmpeg` SHALL look for it in
the absolute folders of `PATH` and SHALL start it by the full path found there. It SHALL NOT
start a file of that name from the current folder, also on Windows, and SHALL skip an empty or
relative entry of `PATH`. A program that is not found there SHALL count as not installed. A
command the owner sets, such as `YT_DLP_CMD`, SHALL be used as given.

#### Scenario: A file of the same name in the base
- **WHEN** a script runs with a base as the current folder, and the base has a file `gh.bat`, `git.exe` or `yt-dlp.bat` in its root
- **THEN** that file is not started

#### Scenario: Helpers that yt-dlp starts
- **WHEN** the ingest runs yt-dlp and `YT_DLP_CMD` is not set
- **THEN** yt-dlp runs in an empty temporary folder, not in the base, and the folder is deleted afterwards

#### Scenario: Not installed
- **WHEN** no absolute folder of `PATH` has the program
- **THEN** the script behaves as it does without that program
