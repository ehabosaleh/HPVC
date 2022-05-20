import requests
import mysql.connector
import socket
from monitor import *
import threading
import pickle
import register
port=5050
user_name="root"
password_code="password"
database_name="ServerDB"
total_computing_power=0
#host_ip=Monitor.get_public_ip()
host_ip=Monitor.get_local_ip()
mac=Monitor.get_mac()
mydb=mysql.connector.connect(host=host_ip,user=user_name,password=password_code,database=database_name)
cursor=mydb.cursor()
import time
import datetime
def get_respondents():
	#register.update_ip()
	s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

	s.bind(('',port)) #banding the port to any the address the machine  happens to have
	s.listen(5)
	sql_code="select sub_peer_ip from network_tree where mac_address='{}'".format(mac)
	cursor=mydb.cursor()
	values=str(mac)
	cursor.execute(sql_code)
	IPs=cursor.fetchall()
	conn, addr= s.accept()
	print("connected by:",addr)
	t=threading.Thread(target=send_request, args=(conn,))
	t.start()
	t.join()
	s.close()
	#time.sleep(60)	
			
def send_request(conn):
	conn.send(bytes(pickle.dumps(["enquire",Monitor.get_mac()])))
	conn.close()

	
	

