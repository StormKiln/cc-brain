## Data handling (shared by every data persona)

These rules add to the working protocol for every persona that reads data.

### 1. Read only

A data persona only reads data sources: hosted, production, shared or
local (rule 3 says which are local; a shared source is hosted). It may
copy data into the run's raw-data folder (rule 5) and work on the copy.

The one exception is the data-engineer. Its **writable set** is defined
once, here. Wherever it is quoted, quote this exact line:

> The data-engineer may write only to a database file or container it created on this machine for this run, or a copy on this machine (file, or container it started) that the brief names; never a database reached over a network (including a file on a network mount or in a cloud-synced folder), or a localhost port it did not start, whatever the brief calls it.

### 2. Make each read read-only

For a hosted or production source, the brief must name the read-only
mechanism: a read-only role or credential, or a connection the user said is
read-only. Without one, stop with `STATUS: blocked`. A session setting such
as `SET TRANSACTION READ ONLY` is an extra guard, never the mechanism.

Where the tool allows it, also make each read read-only mechanically:

- SQLite: `sqlite3 -readonly -safe`, or `?mode=ro`;
- DuckDB: `read_only=True`, or `ATTACH … (READ_ONLY)`;
- Postgres and similar: a read-only role, plus `SET TRANSACTION READ ONLY`
  as the extra guard;
- HTTP: `GET` only, and never an endpoint that starts work or cost (an
  export, a job), even with `GET`.

Never call an MCP or connector tool that can create, update, delete or run
writes, even when the session has it.

### 3. Approved sources and a budget

- A source is **local** only if it is a file on a local disk, or a server
  process running on this machine (a local install, or a container it can
  see), and the persona has confirmed that. For a file, confirm the resolved
  path is on a local disk (for example with `df` on the path), because a
  symlink or mount can point at a network share. Everything else is **hosted**,
  and the rest of this rule applies: a port that forwards elsewhere (check
  with `lsof -nP -iTCP:<port> -sTCP:LISTEN` and the owning process), a
  network or cloud-synced mount, a shared source, or anything it can't
  confirm. If unsure, stop with `STATUS: blocked`. A local source needs
  neither an approval nor a budget.
- A data persona queries a hosted or production source only when the brief
  names that source, says the user approved read-only queries of it in this
  run, and gives the budget the user approved with it. The budget is in the
  unit the brief states: requests, rows scanned or money.
- The Orchestrator records the source and the budget in the packet log. It
  tracks what is left. After each data persona's report, it logs the spend
  that persona reported. The next brief that uses the source gives the
  budget remaining.
- Without an approval and a budget, the persona stops with `STATUS: blocked`
  and names what it needs.
- Protocol rule 10 is about writes: an approved, budgeted read-only query,
  through the deployed application's API or a read-only connection, is
  allowed on production too.
- If a permission check blocks an approved read, stop with `STATUS: blocked`
  and name the block; never retry it another way.

### 4. Estimate before the first request

- Before the first request, the persona estimates the cost in the budget's
  unit.
- If the estimate exceeds what is left of the budget, it stops before that
  request and asks.
- It keeps a running tally in the budget's unit and stops when the tally
  reaches the approved budget, even mid-query or mid-pagination, and reports
  what it spent so far. A single statement's cost is only known afterwards,
  so bound each statement on the server (a `LIMIT`, a statement timeout, a
  bytes-billed cap) so one request can't spend more than what is left; when
  that isn't possible, it stops and says so. If the unit can't be measured,
  it stops and says so.
- It prefers bounded queries and samples, and reports what it spent.
- Later data personas spend from the same recorded budget.

### 5. Where data may go

- Raw extracts go to `~/.cc-brain/tasks/.scratch/<repo>/<slug>/`. The folder
  is outside the packet, and later data personas in the same run can read
  it. The Orchestrator creates it (mode 700) before the first data persona's
  brief, deletes it when the run ends or is aborted, and logs both. When a
  data run is paused, it tells the user the folder still exists.
- A data persona never writes in any repository directory, the main clone
  included.
- Packets and work items may hold counts, aggregates and internal numeric
  IDs. They never hold names, email addresses, free text, raw rows, secrets
  or credentials. Here "names" means the names of people, customers or sites.
  Packet logs, reports and work items refer to a source by its role (for
  example "staging reporting API"), never by a customer or site name.
- For data personas, this is what "customer data" means in protocol rule 5.

### 6. No credentials

Connectors and credentials stay in the user's own skills. A persona refers
to them only by the skill's name or the environment variable's name. It
never copies connection strings with credentials into queries, scripts,
reports or the packet.
