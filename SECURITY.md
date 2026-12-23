# Security

Please report a vulnerability through **Security > Report a vulnerability** on the GitHub page of this project, not in a public
issue.

Most interesting are ways for a website to read lessons or the access token, to make JotAlong contact another computer
without permission, or to write outside the chosen folders. The design is described in
[docs/development/architecture.md](docs/development/architecture.md#security).

A program already running under your user account can read JotAlong' files. That is outside what JotAlong can prevent.
