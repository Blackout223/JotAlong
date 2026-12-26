# Security

Please report a vulnerability through **Security > Report a vulnerability** on the GitHub page of this project, not in a public
issue.

Most interesting are ways for a website to read lessons or the access token, to make JotAlong contact another computer
without permission, or to write outside the chosen folders. The design is described in
[docs/development/architecture.md](docs/development/architecture.md#security).

A plugin is a program too: it can do what you can do, so add only plugins that you trust.

A program already running under your user account can read JotAlong's files. That is outside what JotAlong can prevent.
