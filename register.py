import mysql.connector
from 	monitor import *
import datetime
user_name="root"
password_code="password"
database_name="ServerDB"
#host_ip=Monitor.get_public_ip()
host_ip=Monitor.get_local_ip()
#host_ip="103.214.62.95"
mydb=mysql.connector.connect(host=host_ip,user=user_name,password=password_code,database=database_name)

def add_record(mac,ip,table,ram=0,flops=0):
		sql_code=''
		values=()
		cursor=mydb.cursor()
		if not existed(mac,table):
			
			sub_mac=Monitor.get_mac()
			#sub_ip=Monitor.get_public_ip()
			sub_ip=Monitor.get_local_ip()
			if table=="network_tree":
				sql_code="insert into network_tree(mac_address,ip_address,sub_peer_mac,sub_peer_ip,date_time) values(%s,%s,%s,%s,%s)"
				values=(mac,ip,sub_mac,sub_ip,datetime.datetime.now())

			elif table=="computing_tree":
				sql_code="insert into computing_tree(mac_address,ip_address,sub_peer_mac,sub_peer_ip,available_flops,available_RAM,date_time) values(%s,%s,%s,%s,%s,%s,%s)"
				values=(mac,ip,sub_mac,sub_ip,flops,ram,datetime.datetime.now())

			cursor.execute(sql_code,values)
			mydb.commit()
		else:

			update_record(mac,table,ram,flops)
			
def delete_record(mac,table):
		delete_code=''
		values=()
		cursor=mydb.cursor()
		sub_mac=Monitor.get_mac()
		if  existed(mac,table):
			if table=="network_tree":
				delete_code="delete from network_tree where mac_address=%s and sub_peer_mac=%s"
				values=(mac,sub_mac)
			elif table=="computing_tree":
				delete_code="delete from computing_tree where mac_address=%s and sub_peer_mac=%s"
				values=(mac,sub_mac)
			cursor.execute(delete_code,values)
			mydb.commit()
			
def is_super_peer(table):
		cursor=mydb.cursor()
		values=()
		check_code=""
		if table=="network_tree":
			check_code=check_code="select exists(select * from network_tree where mac_address=%s)"
		elif table=="computing_tree":
			check_code=check_code="select * from computing_tree where mac_address=%s and mac_address != sub_peer_mac"
		values=(Monitor.get_mac(),)
		cursor.execute(check_code,values)
		results=cursor.fetchall()
		if (len(results)>0):
			return True;
		else:
			return False

def existed(mac,table):
		cursor=mydb.cursor()
		sub_mac=Monitor.get_mac()
		check_code=''
		values=()
		if table=="network_tree":
			check_code="select exists(select * from network_tree where mac_address=%s and sub_peer_mac=%s)"
		elif table=="computing_tree":
			check_code="select exists(select * from computing_tree where mac_address=%s and sub_peer_mac=%s)"
		values=(mac,sub_mac,)
		cursor.execute(check_code,values)
		result=cursor.fetchone()
		if result[0]==1:
			return True
		elif result[0]==0:
			return False
def update_record(mac,table,ram=0,flops=0):
	update_code=''
	values=()
	cursor=mydb.cursor()
	sub_peer_ip=Monitor.get_public_ip()
	sub_peer_ip=Monitor.get_local_ip()
	
	sub_mac=Monitor.get_mac()
	
	if table=="network_tree":

			update_code="Update network_tree set sub_peer_ip=%s,date_time=%s where mac_address=%s and sub_peer_mac=%s"
			values=(sub_peer_ip,datetime.datetime.now(),mac,sub_mac)
	elif table=="computing_tree":
			update_code="Update computing_tree set sub_peer_ip=%s, available_flops=%s,available_RAM=%s,date_time=%s where mac_address=%s and sub_peer_mac=%s"
			values=(sub_peer_ip,flops,ram,datetime.datetime.now(), mac,sub_mac)
	cursor.execute(update_code,values)
	mydb.commit()
	
def update_ip():
	mac=Monitor.get_mac()
	new_ip=Monitor.get_public_ip()
	new_ip=sub_peer_ip=Monitor.get_local_ip()
	sql_code_0="Update network_tree set sub_peer_ip=%s,date_time=%s where sub_peer_mac=%s"
	sql_code_1="Update network_tree set ip_address=%s, date_time=%s where mac_address=%s"
	sql_code_2="Update computing_tree set sub_peer_ip=%s, date_time=%s where sub_peer_mac=%s"
	sql_code_3="Update computing_tree set ip_address=%s, date_time=%s where mac_address=%s"
	values=(new_ip,datetime.datetime.now(),mac)
	cursor=mydb.cursor()
	cursor.execute(sql_code_0,values)
	mydb.commit()
	cursor.execute(sql_code_1,values)
	mydb.commit()
	cursor.execute(sql_code_2,values)
	mydb.commit()
	cursor.execute(sql_code_3,values)
	mydb.commit()
	
			
