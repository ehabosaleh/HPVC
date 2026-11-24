"""Super-peer query: ask every sub-peer for fresh resources (section 3.1,
"send query requests to the connected sub-peer(s)") and print the
accumulated computing power of this subtree (Eq. 2).

Run it on a machine whose peer is running:  python peer_query.py
"""
import register
from monitor import Monitor
from server_request_thread import get_respondents


def main():
	answered = get_respondents()
	print("this peer:", Monitor.get_mac(), "local FLOPS (Eq. 1): %.2f" % Monitor.available_flops())
	for peer in register.sub_peers(only_alive=False):
		mark = "answered" if peer["mac"] in answered else "no answer"
		print("  sub-peer %-20s %-15s flops=%-10.2f ram=%5.1f%%  %s"
		      % (peer["mac"], peer["ip"], peer["flops"], peer["ram"], mark))
	print("total FLOPS (Eq. 2): %.2f" % register.total_computing_power())


if __name__ == "__main__":
	main()
