import socket
from monitor import *
import pickle
import register
import server_request_thread
import time

def respond_to_request(server_ip,port):
	
	while True:
		s=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
		try:
			time.sleep(60)
			s.connect((server_ip,port))
		except :
			continue;
		#break;
			
		data=s.recv(4096)
		data_variable=pickle.loads(data) 
		s.close()
		if data_variable[0]=="enquire":
			register.add_record(data_variable[1],server_ip,"computing_tree", Monitor.get_available_ram(),Monitor.available_flops())
			#if register.is_super_peer("computing_tree"):
					#t=threading.Thread(target=import_server_request_thread.get_respondents, args=())
					#t.start()
					#t.join()
			
			
			
