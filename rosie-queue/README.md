# rosie-queue

Reverse command bridge: Elara (cloud) drops command JSON into `commands/pending/`, the ROSIE poller on Darren's Windows box picks it up, runs it, and drops the result into `commands/done/`.

Private repo = the access control. Only repo writers can issue commands.
