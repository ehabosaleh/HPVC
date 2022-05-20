import socket
from monitor import *
import pickle
import register
import server_request_thread
import time
import datetime
import mysql.connector

user_name="root"
password_code="password"
database_name="ServerDB"
#host_ip=Monitor.get_public_ip()
host_ip=Monitor.get_local_ip()
#host_ip="103.214.62.95"
mydb=mysql.connector.connect(host=host_ip,user=user_name,password=password_code,database=database_name)

mac=Monitor.get_mac()
def respond_to_request():
		#register.update_ip()
		cursor=mydb.cursor()
		sql_code="select port from network_tree where sub_peer_mac=%s"
		values=(mac,)
		cursor.execute(sql_code,values)
		ports=cursor.fetchall()
		for port in ports:

			sql_code="select ip_address from network_tree where sub_peer_mac=%s and port=%s"
			values=(mac,port[0])
			cursor.execute(sql_code,values)
			server_ip_address=cursor.fetchall()
			server_ip=server_ip_address[0][0];
			s=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
			try:
				#time.sleep(60)
				s.connect((server_ip,port[0]))
			except :
				continue;
			
			
		data=s.recv(4096)
		data_variable=pickle.loads(data) 
		s.close()
		if data_variable[0]=="enquire":
			register.add_record(data_variable[1],server_ip,"network_tree")
			register.add_record(data_variable[1],server_ip,"computing_tree", Monitor.get_available_ram(),Monitor.available_flops())
			#if register.is_super_peer("computing_tree"):
					#t=threading.Thread(target=import_server_request_thread.get_respondents, args=())
					#t.start()
					#t.join()
			
			
			
