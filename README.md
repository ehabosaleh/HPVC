# middle-ware

Peer-to-peer volunteer computing middleware, following the design in E. Saleh, B. S. Chandrasekar, *Development of a new framework for high performance volunteer computing*, Int. J. Inf. Technol. (2024), doi:10.1007/s41870-024-02278-y.

There is no central server: every volunteer runs the same program and acts as a client towards the peer that invited it (its super-peer) and as a server towards the peers it invited (its sub-peers). The peers form a tree.

## Components (paper, Fig. 4)

| Paper component | File |
|---|---|
| TCP socket, super-peer side (query sub-peers, send jobs, receive result packets) | `server_request_thread.py`, `protocol.py` |
| TCP socket, sub-peer side (join, report resources) | `client_listen_thread.py` |
| Monitor / monitoring routine (3.6) | `monitor.py` |
| Work engine, work pool, result pool (3.2, 3.4, 3.5) | `work_engine.py` |
| Global scheduler, Eqs. (1)–(5), task migration (3.3) | `scheduler.py` |
| Lookup tables `network_tree`, `computing_tree` (section 4) | `register.py`, `schema.sql`, `db.py` |
| Task types (what volunteers can compute) | `tasks.py` |
| Project invitations, message signing | `security.py` |
| Desktop interface | `server-peer.py` |
| Command line | `peer.py`, `peer_query.py` |

## Running

```sh
pip install -r requirements.txt
mysql -u root -p < schema.sql          # tables are also created on first start

python peer.py run                          # creates a project; prints an invitation
python peer.py invite                       # print this peer's invitation again
python peer.py run --invite mwinv:...       # a volunteer accepting an invitation
python peer.py submit monte_carlo_pi '{"samples": 5000000}'
python peer.py status
python peer.py leave <super-peer-id>
python server-peer.py --invite mwinv:...    # same, with the Tk interface
```

Any member can print an invitation, so the network grows the way the paper describes: each volunteer can invite others, who become its sub-peers. The CLI commands read the project key from the local database, so run them with the same `MW_DB_*` / `MW_SQLITE_PATH` settings as the peer.

All settings are environment variables (see `config.py`): `MW_DB_*` for the database (`MW_DB_BACKEND=sqlite` needs no MySQL server), `MW_PORT`,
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
python -m unittest discover -s tests       # about 15 seconds
```

`tests/test_units.py` covers task splitting, Eqs. (3) and (5), RSD, signing
and invitations. `tests/test_network.py` starts five real peers and covers:
- building the tree by invitation
- jobs over the whole tree
- rejecting outsiders
- loop prevention
- migrating work away from a busy volunteer
- failover after a super-peer fails, and after the root fails

## Security

The paper proposes `exec()` for the work engine. Running code received from
other machines would let any peer take over every volunteer's computer, so
peers only run the task types registered in `tasks.py`, and messages are JSON
rather than pickle.

Messages are signed with the project key (HMAC-SHA256) and expire after five
minutes, so only holders of an invitation can join, submit work or give
orders to a peer. Traffic is not encrypted. Every member holds the key, so
the system does not protect against a malicious member, for example one
returning wrong results. Use BOINC-style replication (paper, section 2.2) for
that. Running arbitrary project code safely needs a sandbox (VM
or container), as the paper notes.
