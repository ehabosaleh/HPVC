import psutil
from requests.exceptions import ConnectionError
from requests import get
import uuid
import cpuinfo
import pandas 
import numpy
import socket

class Monitor():
	cpu_list_0='https://boinc.bakerlab.org/rosetta/cpu_list.php'
	cpu_list_1='https://setiathome.berkeley.edu/cpu_list.php'

	@classmethod	
	def cpu_usage(cls):
		return psutil.cpu_percent()

	@classmethod
	def cpu_availability(cls):
		return (100 -cls.cpu_usage())
	@classmethod
	def core_count(cls,logical):
		return psutil.cpu_count(logical)
	@classmethod
	def cpu_frequency(cls):
		return psutil.cpu_freq()[2]
	@classmethod
	def get_mac(cls):
		return hex(uuid.getnode())
	@classmethod
	def get_available_ram(cls):
		return 100-psutil.virtual_memory()[2]
	@classmethod
	def get_public_ip(cls):
		public_ip=''
		try:
			public_ip=get('https://api.ipify.org').text

		except ConnectionError as e:
			public_ip=""

		return public_ip
	@classmethod		
	def get_local_ip(cls):
		local_ip=''
		s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
		try:
			s.connect(("8.8.8.8", 80))
			local_ip=s.getsockname()[0]
		except ConnectionError as e:
			s.connect(("255.255.255.0", 1))
			local_ip=local_ip=s.getsockname()[0]
		return local_ip
		
	@classmethod
	def peak_flops(cls):
		cpu_model=cpuinfo.get_cpu_info()['brand_raw']
		table=pandas.read_html(cls.cpu_list_0)
		table=numpy.array(table[0])
		peak_flops=50
		for row in table:
			if cpu_model in str(row[0]):
				peak_flops= row[3]
				break;
		return peak_flops
	@classmethod
	def available_flops(cls):
		return (cls.cpu_availability() * cls.peak_flops() * cls.core_count(False))/100
