"""Peer-to-peer volunteer computing middleware.

Implements the framework of E. Saleh and B. S. Chandrasekar, "Development of a
new framework for high performance volunteer computing", Int. J. Inf. Technol.
(2024), doi:10.1007/s41870-024-02278-y.

Subpackages:
    middleware.network   TCP sockets: protocol, server (super-peer side),
                         client (sub-peer side), invitations and signing
    middleware.compute   monitor, work engine, global scheduler, task types
    middleware.storage   database access and the peer-tree lookup tables
"""

__version__ = "0.2.0"
