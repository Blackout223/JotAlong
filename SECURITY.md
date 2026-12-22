# Security

Please report a vulnerability through **Security > Report a vulnerability** on the GitHub page of this project, not in a public
issue.

Most interesting are ways for a website to read lessons or the access token, to make AutoNotes contact another computer
without permission, or to write outside the chosen folders. The design is described in
[docs/architecture.md](docs/architecture.md#security).

A program already running under your user account can read AutoNotes' files. That is outside what AutoNotes can prevent.
