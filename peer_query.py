from server_request_thread import *
from client_listen_thread import *
from monitor import *
import threading
from monitoring import*
from mysql import *


user_name="root"
password_code="password"
database_name="ServerDB"
host_ip=Monitor.get_local_ip()
mydb=mysql.connector.connect(host=host_ip,user=user_name,password=password_code,database=database_name)
cursor=mydb.cursor()
my_mac=Monitoring.get_mac()
sql_code="select sub_peer_ip from network_tree where mac_address=%s"
values=(my_mac)
cursor.execute(sql_code,values)
results=cursor.fetchall()

for peer in results:
	
	server_request=threading.Thread(target=get_respondents, args=())
	server_request.start()
	server_request.join()
