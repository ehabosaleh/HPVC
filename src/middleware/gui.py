"""Desktop interface of a peer (runs the peer itself in the background).

    middleware gui [--port 5050] [--invite mwinv:...]      (or: middleware-gui)

Shows this machine's resources and work-engine state, its sub-peers with the
FLOPS they offer, lets the user accept an invitation (join a super-peer) and
submit jobs that the global scheduler spreads over the network.
"""
import json
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from middleware.compute import scheduler, tasks, work_engine
from middleware.compute.monitor import Monitor
from middleware.network import client, security, server
from middleware.storage import register


class ServerFrame(ttk.Frame):
    REFRESH_MS = 2000

    def __init__(self):
        super().__init__()
        self.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self.initUI()
        self.refresh()

    def initUI(self):
        self.master.title("Peer as server interface")
        menubar = tk.Menu(self.master)
        self.master.config(menu=menubar)
        fileMenu = tk.Menu(menubar)
        fileMenu.add_command(label="Exit", command=self.onExit)
        menubar.add_cascade(label="File", menu=fileMenu)

        # --- this peer -----------------------------------------------------
        info = ttk.LabelFrame(self, text="This peer")
        info.pack(fill=tk.X)
        self.info_vars = {}
        for row, key in enumerate(["Identifier", "Address", "CPU availability", "Available RAM",
                                   "Local FLOPS (Eq. 1)", "Total FLOPS (Eq. 2)", "Work engine", "Super-peers"]):
            ttk.Label(info, text=key + ":").grid(row=row, column=0, sticky=tk.W, padx=4)
            var = tk.StringVar()
            ttk.Label(info, textvariable=var).grid(row=row, column=1, sticky=tk.W, padx=4)
            self.info_vars[key] = var

        # --- join ------------------------------------------------------------
        join = ttk.LabelFrame(self, text="Project invitation")
        join.pack(fill=tk.X, pady=(8, 0))
        self.join_entry = ttk.Entry(join)
        self.join_entry.insert(0, "paste an invitation (mwinv:...) or a member's host:port")
        self.join_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4, pady=4)
        ttk.Button(join, text="Join", command=self.onJoin).pack(side=tk.LEFT, padx=4)
        ttk.Button(join, text="My invitation", command=self.onInvite).pack(side=tk.LEFT, padx=4)

        # --- sub-peers ---------------------------------------------------------
        subs = ttk.LabelFrame(self, text="Sub-peers")
        subs.pack(fill=tk.BOTH, expand=True, pady=(8, 0))
        cols = ("mac", "ip", "flops", "ram", "seen")
        self.sub_tree = ttk.Treeview(subs, columns=cols, show="headings", height=6)
        for c, w in zip(cols, (120, 110, 80, 60, 130)):
            self.sub_tree.heading(c, text=c)
            self.sub_tree.column(c, width=w)
        self.sub_tree.pack(fill=tk.BOTH, expand=True)

        # --- submit --------------------------------------------------------------
        submit = ttk.LabelFrame(self, text="Submit a job")
        submit.pack(fill=tk.X, pady=(8, 0))
        self.task_type = ttk.Combobox(submit, values=list(tasks.TASK_TYPES), state="readonly", width=16)
        self.task_type.current(0)
        self.task_type.bind("<<ComboboxSelected>>", self.onTaskType)
        self.task_type.pack(side=tk.LEFT, padx=4, pady=4)
        self.params = ttk.Entry(submit)
        self.params.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4)
        self.onTaskType()
        ttk.Button(submit, text="Run", command=self.onSubmit).pack(side=tk.LEFT, padx=4)

        # --- jobs ------------------------------------------------------------------
        jobs = ttk.LabelFrame(self, text="Jobs (work pool)")
        jobs.pack(fill=tk.BOTH, expand=True, pady=(8, 0))
        cols = ("task", "type", "status", "result")
        self.job_tree = ttk.Treeview(jobs, columns=cols, show="headings", height=6)
        self.job_tree.bind("<Double-1>", self.onJobDetails)
        for c, w in zip(cols, (100, 110, 70, 220)):
            self.job_tree.heading(c, text=c)
            self.job_tree.column(c, width=w)
        self.job_tree.pack(fill=tk.BOTH, expand=True)

    def onTaskType(self, event=None):
        self.params.delete(0, tk.END)
        self.params.insert(0, json.dumps(tasks.TASK_TYPES[self.task_type.get()]["example"]))

    def onJoin(self):
        text = self.join_entry.get().strip()
        try:
            if text.startswith(security.INVITE_PREFIX):
                mac = client.accept_invitation(text)
            else:
                host, _, port = text.rpartition(":")
                mac = client.join(host, int(port))
            messagebox.showinfo("Joined", "Now a sub-peer of %s" % mac)
        except Exception as e:
            messagebox.showerror("Join failed", str(e))

    def onInvite(self):
        try:
            invitation = security.make_invitation(Monitor.get_advertised_ip(), server.port)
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
            v["Address"].set("%s:%s" % (Monitor.get_advertised_ip(), server.port))
            v["CPU availability"].set("%.1f %%" % Monitor.cpu_availability())
            v["Available RAM"].set("%.1f %%" % Monitor.get_available_ram())
            v["Local FLOPS (Eq. 1)"].set("%.2f GFLOPS" % Monitor.available_flops())
            v["Total FLOPS (Eq. 2)"].set("%.2f GFLOPS" % register.total_computing_power())
            v["Work engine"].set(work_engine.ENGINE.state)
            v["Super-peers"].set(", ".join("%s (%s)" % (m, ip) for m, ip, _ in register.super_peers()) or "none")

            self.sub_tree.delete(*self.sub_tree.get_children())
            for p in register.sub_peers(only_alive=False):
                self.sub_tree.insert("", tk.END, values=(p["mac"], p["ip"], "%.2f" % p["flops"], "%.0f%%" % p["ram"],
                                                      p["last_seen"] + ("" if p["alive"] else " (offline)")))
            self.job_tree.delete(*self.job_tree.get_children())
            for j in sorted(scheduler.WORK_POOL.jobs(), key=lambda j: -j["submitted"]):
                self.job_tree.insert("", tk.END, values=(j["task_id"], j["task_type"], j["status"],
                                                      json.dumps(j.get("result", ""))))
        except Exception as e:
            print("refresh error:", e)
        self.after(self.REFRESH_MS, self.refresh)

    def onExit(self):
        self.quit()


def run(port=None, invite=None, join=None):
    """Start the peer and open the window (blocks until it is closed)."""
    from middleware.cli import start_peer
    start_peer(port, invite, join)
    root = tk.Tk()
    root.geometry("560x760")
    ServerFrame()
    root.mainloop()


def main(argv=None):
    """Entry point of the ``middleware-gui`` command."""
    from middleware.cli import build_parser
    args = build_parser().parse_args(["gui"] + list(sys.argv[1:] if argv is None else argv))
    run(args.port, args.invite, args.join)


if __name__ == "__main__":
    main()
