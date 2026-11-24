"""Bookkeeping of the peer tree in the local database.

A row (mac_address, sub_peer_mac) means "sub_peer_mac is a sub-peer of
mac_address". When the sub-peer arguments are omitted they default to this
machine, which is how a sub-peer records its own super-peers (the original
behaviour). A super-peer passes the sub-peer's details explicitly.
"""
import datetime

from middleware import config
from middleware.compute.monitor import Monitor
from middleware.storage import db


TABLES = ("network_tree", "computing_tree")


def _check_table(table):
    if table not in TABLES:
        raise ValueError("unknown table: %s" % table)


def _self_mac(sub_mac):
    return sub_mac or Monitor.get_mac()


def add_record(mac, ip, table, ram=0, flops=0, sub_mac=None, sub_ip=None, port=config.PORT, sub_port=config.PORT):
    _check_table(table)
    sub_mac = _self_mac(sub_mac)
    sub_ip = sub_ip or Monitor.get_advertised_ip()
    if existed(mac, table, sub_mac):
        update_record(mac, table, ram, flops, sub_mac=sub_mac, sub_ip=sub_ip, ip=ip, port=port, sub_port=sub_port)
        return
    if table == "network_tree":
        sql_code = ("insert into network_tree(mac_address,ip_address,port,sub_peer_mac,sub_peer_ip,sub_peer_port,date_time) "
                    "values(%s,%s,%s,%s,%s,%s,%s)")
        values = (mac, ip, port, sub_mac, sub_ip, sub_port, db.now())
    else:
        sql_code = ("insert into computing_tree(mac_address,ip_address,sub_peer_mac,sub_peer_ip,available_flops,available_RAM,date_time) "
                    "values(%s,%s,%s,%s,%s,%s,%s)")
        values = (mac, ip, sub_mac, sub_ip, flops, ram, db.now())
    db.execute(sql_code, values)


def delete_record(mac, table, sub_mac=None):
    _check_table(table)
    db.execute("delete from %s where mac_address=%%s and sub_peer_mac=%%s" % table, (mac, _self_mac(sub_mac)))


def is_super_peer(table):
    """True if this machine has at least one sub-peer."""
    _check_table(table)
    row = db.execute("select count(*) from %s where mac_address=%%s and mac_address != sub_peer_mac" % table,
                     (Monitor.get_mac(),), fetch="one")
    return row[0] > 0


def existed(mac, table, sub_mac=None):
    _check_table(table)
    row = db.execute("select count(*) from %s where mac_address=%%s and sub_peer_mac=%%s" % table,
                     (mac, _self_mac(sub_mac)), fetch="one")
    return row[0] > 0


def update_record(mac, table, ram=0, flops=0, sub_mac=None, sub_ip=None, ip=None, port=None, sub_port=None):
    _check_table(table)
    sub_mac = _self_mac(sub_mac)
    sub_ip = sub_ip or Monitor.get_advertised_ip()
    if table == "network_tree":
        update_code = ("Update network_tree set sub_peer_ip=%s, sub_peer_port=coalesce(%s,sub_peer_port), "
                       "ip_address=coalesce(%s,ip_address), port=coalesce(%s,port), date_time=%s "
                       "where mac_address=%s and sub_peer_mac=%s")
        values = (sub_ip, sub_port, ip, port, db.now(), mac, sub_mac)
    else:
        update_code = ("Update computing_tree set sub_peer_ip=%s, ip_address=coalesce(%s,ip_address), "
                       "available_flops=%s, available_RAM=%s, date_time=%s where mac_address=%s and sub_peer_mac=%s")
        values = (sub_ip, ip, flops, ram, db.now(), mac, sub_mac)
    db.execute(update_code, values)


def update_ip():
    """Propagate a change of this machine's IP to every row that mentions it.

    Only the IP columns change: date_time records when a sub-peer last
    reported, and touching it here would make offline peers look alive.
    """
    mac = Monitor.get_mac()
    values = (Monitor.get_advertised_ip(), mac)
    db.execute("Update network_tree set sub_peer_ip=%s where sub_peer_mac=%s", values)
    db.execute("Update network_tree set ip_address=%s where mac_address=%s", values)
    db.execute("Update computing_tree set sub_peer_ip=%s where sub_peer_mac=%s", values)
    db.execute("Update computing_tree set ip_address=%s where mac_address=%s", values)


# --- queries used by the server, scheduler and GUI ------------------------

def _cutoff():
    return db.now() - datetime.timedelta(seconds=config.STALE_AFTER)


def super_peers():
    """Links to the super-peers this machine has joined: [(mac, ip, port)]."""
    return db.execute("select mac_address, ip_address, port from network_tree where sub_peer_mac=%s and mac_address != sub_peer_mac",
                      (Monitor.get_mac(),), fetch="all")


def sub_peers(only_alive=True):
    """This machine's sub-peers with their last reported resources.

    Returns dicts: mac, ip, port, flops, ram, last_seen, alive.
    """
    rows = db.execute(
        "select n.sub_peer_mac, n.sub_peer_ip, n.sub_peer_port, c.available_flops, c.available_RAM, c.date_time "
        "from network_tree n left join computing_tree c "
        "on c.mac_address = n.mac_address and c.sub_peer_mac = n.sub_peer_mac "
        "where n.mac_address=%s and n.sub_peer_mac != n.mac_address",
        (Monitor.get_mac(),), fetch="all")
    cutoff = str(_cutoff())
    peers = []
    for mac, ip, port, flops, ram, seen in rows:
        alive = seen is not None and str(seen) >= cutoff
        if only_alive and not alive:
            continue
        peers.append({"mac": mac, "ip": ip, "port": port, "flops": flops or 0,
                      "ram": ram or 0, "last_seen": str(seen), "alive": alive})
    return peers


def total_computing_power():
    """This machine's FLOPS plus the (already aggregated) FLOPS of live sub-peers."""
    return Monitor.available_flops() + sum(p["flops"] for p in sub_peers())


def prune_stale():
    """Forget sub-peers that have been silent for PRUNE_AFTER seconds."""
    me = Monitor.get_mac()
    cutoff = str(db.now() - datetime.timedelta(seconds=config.PRUNE_AFTER))
    for p in sub_peers(only_alive=False):
        if p["last_seen"] == "None" or p["last_seen"] < cutoff:
            delete_record(me, "network_tree", p["mac"])
            delete_record(me, "computing_tree", p["mac"])


def super_peer_last_seen(super_mac):
    """When we last reached this super-peer (date_time of our link), as text."""
    row = db.execute("select date_time from network_tree where mac_address=%s and sub_peer_mac=%s",
                     (super_mac, Monitor.get_mac()), fetch="one")
    return str(row[0]) if row else None


def touch_super_peer(super_mac):
    db.execute("update network_tree set date_time=%s where mac_address=%s and sub_peer_mac=%s",
               (db.now(), super_mac, Monitor.get_mac()))


def drop_super_peer(super_mac):
    delete_record(super_mac, "network_tree")
    delete_record(super_mac, "computing_tree")


# --- chain of super-peers up to the project owner --------------------------

def ancestors():
    """[{mac, ip, port}] from our super-peer (first) up to the root (last)."""
    rows = db.execute("select mac, ip, port from ancestors order by position", fetch="all")
    return [{"mac": m, "ip": ip, "port": int(port)} for m, ip, port in rows]


def set_ancestors(chain):
    db.execute("delete from ancestors")
    for i, a in enumerate(chain):
        db.execute("insert into ancestors(position, mac, ip, port) values(%s,%s,%s,%s)",
                   (i, a["mac"], a["ip"], int(a["port"])))
