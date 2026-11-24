"""Desktop interface of a peer (runs the peer itself in the background).

    python server-peer.py [--port 5050] [--invite mwinv:...]

Shows this machine's resources and work-engine state, its sub-peers with the
FLOPS they offer, lets the user accept an invitation (join a super-peer) and
submit jobs that the global scheduler spreads over the network.
"""
import argparse
import json
import threading
from tkinter import *
from tkinter import messagebox
from tkinter.ttk import *

import client_listen_thread
import monitor
import register
import scheduler
import security
import server_request_thread
import tasks
import work_engine
from monitor import Monitor


class ServerFrame(Frame):
	REFRESH_MS = 2000

	def __init__(self):
		super().__init__()
		self.pack(fill=BOTH, expand=True, padx=8, pady=8)
		self.initUI()
		self.refresh()

	def initUI(self):
		self.master.title("Peer as server interface")
		menubar = Menu(self.master)
		self.master.config(menu=menubar)
		fileMenu = Menu(menubar)
		fileMenu.add_command(label="Exit", command=self.onExit)
		menubar.add_cascade(label="File", menu=fileMenu)

		# --- this peer -----------------------------------------------------
		info = LabelFrame(self, text="This peer")
		info.pack(fill=X)
		self.info_vars = {}
		for row, key in enumerate(["Identifier", "Address", "CPU availability", "Available RAM",
		                           "Local FLOPS (Eq. 1)", "Total FLOPS (Eq. 2)", "Work engine", "Super-peers"]):
			Label(info, text=key + ":").grid(row=row, column=0, sticky=W, padx=4)
			var = StringVar()
			Label(info, textvariable=var).grid(row=row, column=1, sticky=W, padx=4)
			self.info_vars[key] = var

		# --- join ------------------------------------------------------------
		join = LabelFrame(self, text="Project invitation")
		join.pack(fill=X, pady=(8, 0))
		self.join_entry = Entry(join)
		self.join_entry.insert(0, "paste an invitation (mwinv:...) or a member's host:port")
		self.join_entry.pack(side=LEFT, fill=X, expand=True, padx=4, pady=4)
		Button(join, text="Join", command=self.onJoin).pack(side=LEFT, padx=4)
		Button(join, text="My invitation", command=self.onInvite).pack(side=LEFT, padx=4)

		# --- sub-peers ---------------------------------------------------------
		subs = LabelFrame(self, text="Sub-peers")
		subs.pack(fill=BOTH, expand=True, pady=(8, 0))
		cols = ("mac", "ip", "flops", "ram", "seen")
		self.sub_tree = Treeview(subs, columns=cols, show="headings", height=6)
		for c, w in zip(cols, (120, 110, 80, 60, 130)):
			self.sub_tree.heading(c, text=c)
			self.sub_tree.column(c, width=w)
		self.sub_tree.pack(fill=BOTH, expand=True)

		# --- submit --------------------------------------------------------------
		submit = LabelFrame(self, text="Submit a job")
		submit.pack(fill=X, pady=(8, 0))
		self.task_type = Combobox(submit, values=list(tasks.TASK_TYPES), state="readonly", width=16)
		self.task_type.current(0)
		self.task_type.bind("<<ComboboxSelected>>", self.onTaskType)
		self.task_type.pack(side=LEFT, padx=4, pady=4)
		self.params = Entry(submit)
		self.params.pack(side=LEFT, fill=X, expand=True, padx=4)
		self.onTaskType()
		Button(submit, text="Run", command=self.onSubmit).pack(side=LEFT, padx=4)

		# --- jobs ------------------------------------------------------------------
		jobs = LabelFrame(self, text="Jobs (work pool)")
		jobs.pack(fill=BOTH, expand=True, pady=(8, 0))
		cols = ("task", "type", "status", "result")
		self.job_tree = Treeview(jobs, columns=cols, show="headings", height=6)
		self.job_tree.bind("<Double-1>", self.onJobDetails)
		for c, w in zip(cols, (100, 110, 70, 220)):
			self.job_tree.heading(c, text=c)
			self.job_tree.column(c, width=w)
		self.job_tree.pack(fill=BOTH, expand=True)

	def onTaskType(self, event=None):
		self.params.delete(0, END)
		self.params.insert(0, json.dumps(tasks.TASK_TYPES[self.task_type.get()]["example"]))

	def onJoin(self):
		text = self.join_entry.get().strip()
		try:
			if text.startswith(security.INVITE_PREFIX):
				mac = client_listen_thread.accept_invitation(text)
			else:
				host, _, port = text.rpartition(":")
				mac = client_listen_thread.join(host, int(port))
			messagebox.showinfo("Joined", "Now a sub-peer of %s" % mac)
		except Exception as e:
			messagebox.showerror("Join failed", str(e))

	def onInvite(self):
		try:
			invitation = security.make_invitation(Monitor.get_advertised_ip(), server_request_thread.port)
		except Exception as e:
			messagebox.showerror("No invitation", str(e))
			return
		self.clipboard_clear()
		self.clipboard_append(invitation)
		messagebox.showinfo("Invitation copied", "Share this with volunteers (it is on the clipboard):\n\n" + invitation)

	def onSubmit(self):
		task_type = self.task_type.get()
		try:
			params = json.loads(self.params.get())
		except ValueError as e:
			messagebox.showerror("Bad parameters", "Parameters must be JSON: %s" % e)
			return
		# The scheduler blocks until the job is done, so run it off the UI thread.
		threading.Thread(target=scheduler.run_job, args=(task_type, params), daemon=True).start()

	def onJobDetails(self, event=None):
		sel = self.job_tree.selection()
		if not sel:
			return
		task_id = self.job_tree.item(sel[0])["values"][0]
		for j in scheduler.WORK_POOL.jobs():
			if str(j["task_id"]) == str(task_id):
				messagebox.showinfo("Job %s" % task_id, json.dumps(j, indent=2, default=str))

	def refresh(self):
		try:
			v = self.info_vars
			v["Identifier"].set(Monitor.get_mac())
			v["Address"].set("%s:%s" % (Monitor.get_advertised_ip(), server_request_thread.port))
			v["CPU availability"].set("%.1f %%" % Monitor.cpu_availability())
			v["Available RAM"].set("%.1f %%" % Monitor.get_available_ram())
			v["Local FLOPS (Eq. 1)"].set("%.2f GFLOPS" % Monitor.available_flops())
			v["Total FLOPS (Eq. 2)"].set("%.2f GFLOPS" % register.total_computing_power())
			v["Work engine"].set(work_engine.ENGINE.state)
			v["Super-peers"].set(", ".join("%s (%s)" % (m, ip) for m, ip, _ in register.super_peers()) or "none")

			self.sub_tree.delete(*self.sub_tree.get_children())
			for p in register.sub_peers(only_alive=False):
				self.sub_tree.insert("", END, values=(p["mac"], p["ip"], "%.2f" % p["flops"], "%.0f%%" % p["ram"],
				                                      p["last_seen"] + ("" if p["alive"] else " (offline)")))
			self.job_tree.delete(*self.job_tree.get_children())
			for j in sorted(scheduler.WORK_POOL.jobs(), key=lambda j: -j["submitted"]):
				self.job_tree.insert("", END, values=(j["task_id"], j["task_type"], j["status"],
				                                      json.dumps(j.get("result", ""))))
		except Exception as e:
			print("refresh error:", e)
		self.after(self.REFRESH_MS, self.refresh)

	def onExit(self):
		self.quit()


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--port", type=int, default=None)
	ap.add_argument("--invite", metavar="INVITATION", help="accept an invitation (mwinv:...)")
	args = ap.parse_args()

	monitor.start_routine()
	server_request_thread.start_server(args.port)
	if args.invite:
		client_listen_thread.accept_invitation(args.invite)
	elif security.project() is None:
		# Not invited: this peer starts its own project (it can join one later
		# only with a fresh database).
		security.create_project(Monitor.get_mac())
	client_listen_thread.start_heartbeat()

	root = Tk()
	root.geometry('560x760')
	ServerFrame()
	root.mainloop()


if __name__ == '__main__':
	main()
