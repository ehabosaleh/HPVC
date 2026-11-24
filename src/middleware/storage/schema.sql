-- Schema for the middleware's local database (MySQL).
-- Every peer keeps its own copy of these tables.
--
--   mysql -u root -p < src/middleware/storage/schema.sql   (also created automatically)
--
-- network_tree / computing_tree hold one row per (super-peer, sub-peer) link:
--   mac_address / ip_address / port        -> the super-peer
--   sub_peer_mac / sub_peer_ip / sub_peer_port -> the sub-peer
-- A peer stores both its links to its super-peers (it is the sub-peer)
-- and its links to its own sub-peers (it is the super-peer).

CREATE DATABASE IF NOT EXISTS ServerDB;
USE ServerDB;

CREATE TABLE IF NOT EXISTS network_tree (
    mac_address    VARCHAR(64) NOT NULL,
    ip_address     VARCHAR(64) NOT NULL,
    port           INT         NOT NULL DEFAULT 5050,
    sub_peer_mac   VARCHAR(64) NOT NULL,
    sub_peer_ip    VARCHAR(64) NOT NULL,
    sub_peer_port  INT         NOT NULL DEFAULT 5050,
    date_time      DATETIME    NOT NULL,
    PRIMARY KEY (mac_address, sub_peer_mac)
);

CREATE TABLE IF NOT EXISTS computing_tree (
    mac_address     VARCHAR(64) NOT NULL,
    ip_address      VARCHAR(64) NOT NULL,
    sub_peer_mac    VARCHAR(64) NOT NULL,
    sub_peer_ip     VARCHAR(64) NOT NULL,
    available_flops DOUBLE      NOT NULL DEFAULT 0,
    available_RAM   DOUBLE      NOT NULL DEFAULT 0,
    date_time       DATETIME    NOT NULL,
    PRIMARY KEY (mac_address, sub_peer_mac)
);

-- Work units this peer has handed out (as super-peer) or executed (as leaf).
CREATE TABLE IF NOT EXISTS tasks (
    task_id       VARCHAR(64)  NOT NULL,
    unit_id       INT          NOT NULL,
    task_type     VARCHAR(64)  NOT NULL,
    params        TEXT         NOT NULL,
    assigned_mac  VARCHAR(64)  NOT NULL,
    status        VARCHAR(16)  NOT NULL,
    result        TEXT,
    submitted_at  DATETIME     NOT NULL,
    finished_at   DATETIME,
    PRIMARY KEY (task_id, unit_id)
);

-- The project this peer belongs to and its shared secret (see middleware.network.security).
CREATE TABLE IF NOT EXISTS project (
    project_id   VARCHAR(64)  NOT NULL PRIMARY KEY,
    project_key  VARCHAR(128) NOT NULL,
    owner_mac    VARCHAR(64)  NOT NULL,
    created_at   DATETIME     NOT NULL
);

-- This peer's chain of super-peers: position 0 is its super-peer, 1 that
-- peer's super-peer, and so on up to the project owner. Used to refuse joins
-- that would create a loop, and to rejoin higher up when a super-peer fails.
CREATE TABLE IF NOT EXISTS ancestors (
    position  INT          NOT NULL PRIMARY KEY,
    mac       VARCHAR(64)  NOT NULL,
    ip        VARCHAR(64)  NOT NULL,
    port      INT          NOT NULL
);
