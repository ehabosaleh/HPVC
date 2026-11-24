# Design and Implementation of a Peer-to-Peer Middleware for High-Performance Volunteer Computing

There is no central server: every volunteer runs the same program and acts as a client towards the peer that invited it (its super-peer) and as a server towards the peers it invited (its sub-peers). The peers form a tree.

## Documentation
Please refer to both the research papers and the thesis in which the framework designed and tested in SimGrid:
```
Research Articles:
Saleh, E., Shastry, C. A new approach for global task scheduling in volunteer computing systems. Int. j. inf. tecnol. 15, 239–247 (2023). https://doi.org/10.1007/s41870-022-01090-w

Saleh, E., Chandrasekar, B.S. Development of a new framework for high performance volunteer computing. Int. j. inf. tecnol. (2024). https://doi.org/10.1007/s41870-024-02278-y

E. Saleh and C. Shastry, "Task Migration in Volunteer Computing Systems," 2022 4th International Conference on Advances in Computing, Communication Control and Networking (ICAC3N), Greater Noida, India, 2022, pp. 2076-2079, doi: 10.1109/ICAC3N56670.2022.10074085. keywords: {Measurement;Distributed processing;Data centers;Simulation;Computer applications;Peer-to-peer computing;Servers;Distributed Systems;Volunteer Computing;Task Migration;Peer-to-Peer},

Saleh, E., Shastry, C. “Using Heuristic Search Techniques to Reduce Task Migrations in Peer-to-Peer Volunteer Computing Networks”, Periodica Polytechnica Electrical Engineering and Computer Science, 67(3), pp. 355–367, 2023. https://doi.org/10.3311/PPee.21206

Saleh, E., Shastry, C. (2024). Simulation and Modelling of Task Migration in Distributed Systems Using SimGrid. In: Das, B., Patgiri, R., Bandyopadhyay, S., Balas, V.E., Roy, S. (eds) Modeling, Simulation and Optimization. CoMSO 2022. Smart Innovation, Systems and Technologies, vol 373. Springer, Singapore. https://doi.org/10.1007/978-981-99-6866-4_36

PhD Thesis:
https://shodhganga.inflibnet.ac.in/handle/10603/523866?utm_source=chatgpt.com
```

You can also generate a technical content on how the middleware works: architecture, protocol, scheduling, fault tolerance and validation. Rebuild it with
`pip install reportlab && python docs/paper/make_pdf.py`.

## Project layout

```
pyproject.toml
src/middleware/
    cli.py               command line (`middleware ...`)
    gui.py               desktop interface (`middleware gui`)
    query.py             enquire sub-peers, print total FLOPS (`middleware query`)
    config.py            settings, all overridable with MW_* environment variables
    network/
        protocol.py      message framing (JSON over TCP)
        security.py      project invitations, message signing
        server.py        super-peer side of the socket
        client.py        sub-peer side: join, heartbeat, failover
    compute/
        monitor.py       resource measurement and monitoring routine
        work_engine.py   work engine, work pool, result pool
        scheduler.py     global scheduler and task migration
        tasks.py         task types volunteers can run
    storage/
        db.py            MySQL / SQLite connections
        register.py      network_tree / computing_tree lookup tables
        schema.sql
tests/
docs/                   technical report (PDF and its generator), screencast
```

## Components

| Paper component | Module |
|---|---|
| TCP socket, super-peer side (query sub-peers, send jobs, receive result packets) | `middleware.network.server`, `middleware.network.protocol` |
| TCP socket, sub-peer side (join, report resources) | `middleware.network.client` |
| Monitor / monitoring routine (3.6) | `middleware.compute.monitor` |
| Work engine, work pool, result pool (3.2, 3.4, 3.5) | `middleware.compute.work_engine` |
| Global scheduler, Eqs. (1)–(5), task migration (3.3) | `middleware.compute.scheduler` |
| Lookup tables `network_tree`, `computing_tree` (section 4) | `middleware.storage.register`, `middleware.storage.db` |
| Task types (what volunteers can compute) | `middleware.compute.tasks` |
| Project invitations, message signing | `middleware.network.security` |
| Desktop interface | `middleware.gui` |
| Command line | `middleware.cli`, `middleware.query` |

## Running

```sh
pip install .                 # or: pip install -e ".[dev]" while developing
pip install ".[mysql]"        # MySQL backend (the default MW_DB_BACKEND)
pip install ".[flops]"        # optional: look up the CPU's peak FLOPS in BOINC's list

middleware run                          # creates a project; prints an invitation
middleware invite                       # print this peer's invitation again
middleware run --invite mwinv:...       # a volunteer accepting an invitation
middleware submit monte_carlo_pi '{"samples": 5000000}'
middleware status
middleware query
middleware leave <super-peer-id>
middleware gui --invite mwinv:...       # same, with the Tk interface
```

`python -m middleware ...` works too. The tables are created on first start
(or by hand: `mysql -u root -p < src/middleware/storage/schema.sql`).

Any member can print an invitation, so the network grows the way the paper describes: each volunteer can invite others, who become its sub-peers. The CLI commands read the project key from the local database, so run them with the same `MW_DB_*` / `MW_SQLITE_PATH` settings as the peer.

All settings are environment variables (see `src/middleware/config.py`): `MW_DB_*` for the database (`MW_DB_BACKEND=sqlite` needs no MySQL server), `MW_PORT`,
`MW_AVAILABILITY_THRESHOLD` (50 %), `MW_BUSY_AFTER` (600 s), `MW_MONITOR_INTERVAL`
(60 s), and `MW_NODE_ID` / `MW_SQLITE_PATH` to run several peers on one machine.

## How a job runs

1. A job is submitted to any peer; it goes into that peer's work pool.
2. The scheduler gives this peer and each live sub-peer a share proportional to
   its available FLOPS (Eq. 5). A sub-peer that has its own sub-peers reports the
   FLOPS of its whole subtree (Eq. 2) and splits its share again.
3. Each work engine runs its share in chunks. Below 50 % CPU availability it
   pauses; after 10 minutes unavailable it terminates and returns the unfinished
   chunks as leftover work in its result packet.
4. Leftover work, and the whole share of a peer that failed, is migrated to the
   peers that completed their part; the results are merged and returned.

## Churn and failures

- Sub-peers report their resources every `MW_HEARTBEAT_INTERVAL` seconds. One
  silent for `MW_STALE_AFTER` is shown as offline and gets no work. After
  `MW_PRUNE_AFTER` it is forgotten.
- If a super-peer is unreachable for `MW_FAILOVER_AFTER`, its sub-peers rejoin
  the next peer up their chain of ancestors, taking their subtrees with them.
- If the root fails, its sub-peers each join the live sibling with the
  smallest identifier, and that sibling becomes the new root. The network
  survives, which removes BOINC's single point of failure (paper, section 1).
- A peer never accepts a join from a peer above it in the tree, and tasks
  carry their path, so loops cannot form.

## Tests

```sh
pip install -e ".[dev]"
pytest                                     # or: python -m unittest discover -s tests
```

`tests/test_units.py` covers task splitting, Eqs. (3) and (5), RSD, signing
and invitations. `tests/test_network.py` starts five real peers and covers:
- building the tree by invitation
- jobs over the whole tree
- rejecting outsiders
- loop prevention
- migrating work away from a busy volunteer
- failover after a super-peer fails, and after the root fails
