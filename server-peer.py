from tkinter import *
from tkinter.ttk  import *
from monitor import *
class ServerFrame(Frame):
	def __init__(self):
		super().__init__()
		self.initUI()
	def initUI(self):
		self.master.title("Peer as server interface")
		menubar = Menu(self.master)
		self.master.config(menu=menubar)
		fileMenu = Menu(menubar)
		fileMenu.add_command(label="Exit", command=self.onExit)
		menubar.add_cascade(label="File", menu=fileMenu)
	def onExit(self):
		self.quit() 





def main():
	m=Monitor()
	print(m.cpu_usage())
	print(m.cpu_availability())
	print(m.core_count(False))
	print(m.cpu_frequency())
	root=Tk()
	root.geometry('500x670')
	root.resizable(0,0)
	
	sf=ServerFrame()
	root.mainloop()

if __name__ == '__main__':
	main()
