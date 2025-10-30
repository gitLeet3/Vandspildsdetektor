import time
import ntptime
import os
import network
import Wifi
from machine import Pin,I2C
from umqtt.simple import MQTTClient



# MQTT broker detaljer
broker_address = "######"  #Hidden ######
broker_port = 1883
topic = "sensor/temperature"
# Client init
client_id = "ESP32_Publisher"
client_password = "#######" #Hidden ######
client = MQTTClient(client_id, broker_address, port=broker_port, user=client_id, password=client_password)
 #client.username_pw_set(“ESP32_Publisher”, “#######”)


#I2C konfiguration
i2c = I2C(0, scl=Pin(22), sda=Pin(21)) 
#Sensor konfiguration
TCA_ADDR = 0x48 #Adresse
TCA_ADDR_KLAT = 0x49
TEMP_REG = 0x00 #Register
CONFIG_REG = 0x01 
RESOLUTION_VALUE = 0x60 #12Bit resolution
SHUTDOWN = 0x00
ONESHOT = 0x01

#Vandspild Threshholds
temp_diff_max = 3.0
start_time = None  
leakage_flag = False

def init_sensor(addr):
    i2c.writeto_mem(addr, CONFIG_REG, bytearray([RESOLUTION_VALUE]))

def set_sensor_mode(addr, mode):
    if mode == "SHUTDOWN":
        i2c.writeto(addr, bytes([CONFIG_REG, SHUTDOWN]))
    elif mode == "ONESHOT":
        i2c.writeto(addr, bytes([CONFIG_REG, ONESHOT]))

def read_temperature(addr):
    set_sensor_mode(addr, ONESHOT)                  #Vågner op til oneshot
    time.sleep(0.01)                                    #Sikrer at sensor mode tager effekt
    data = i2c.readfrom_mem(addr, TEMP_REG, 2)          #Læser 2 Bytes fra memory register
    raw_temp = (data[0] << 8) | data[1]                 #Konverterer 2 Bytes til 16bit værdi
    temperature = raw_temp >> 4                         #Bitshifter 16bit værdien med 4 bits, fordi temperatur sensoren kun bruger 12bit til at læse temp, og de sidste 4 er config bits som ikke har noget med temperatur at gøre
    temperature_celsius = temperature * 0.0625          #Ifølge databladet det som bit værdien skal ganges med (Resolution)
    
    set_sensor_mode(addr, SHUTDOWN)                 #Lukker ned og venter til næste måling
    return temperature_celsius


# Bestemmer tidspunktet ved at simulere et timestamp
def get_timestamp():
    current_time = time.localtime()
    timestamp = f"{current_time[2]:02d}-{current_time[1]:02d}-{current_time[0]} {current_time[3]:02d}:{current_time[4]:02d}"
    return timestamp

def send_payload(temp_air, temp_pipe, temp_diff, leakage_flag):
    timestamp = get_timestamp()
    payload = f'{{"Timestamp": "{timestamp}", "Temp_air": {temp_air}, "Temp_pipe": {temp_pipe}, "Temp_diff": {temp_diff}, "Leakage": {leakage_flag}}}'
    return payload


def detect_leakage(temp_diff, temp_diff_max, start_time, leakage_flag=False):
   
    current_time = time.time()
    
    
    if float(temp_diff) > float(temp_diff_max):
        if start_time == None:
            start_time = time.time()
        if (current_time - start_time) > 300:
            leakage_flag = True
 
 
    if temp_diff < temp_diff_max:
        start_time = None
 
    return start_time, leakage_flag
 


#Initialiserer sensor og shutdown mode               
init_sensor(TCA_ADDR)
init_sensor(TCA_ADDR_KLAT)
time.sleep(0.01)
set_sensor_mode(TCA_ADDR, SHUTDOWN)
set_sensor_mode(TCA_ADDR_KLAT, SHUTDOWN)

# Forbinder til MQTT broker

Wifi.wifi()
time.sleep(0.1)
ntptime.settime()

# Main loop til måling og logging af temperatur
while True:
    client.connect()

    temp_air = read_temperature(TCA_ADDR)                                                                     # Sensor 1
    temp_pipe = read_temperature(TCA_ADDR_KLAT)                                                             # Sensor 2
    temp_diff = abs(temp_air - temp_pipe)

    start_time, leakage_flag = detect_leakage(temp_diff, temp_diff_max, start_time, leakage_flag=False)


    payload = send_payload(temp_air, temp_pipe, temp_diff,leakage_flag)
    client.publish(topic, str(payload))
 
    print(f"Published: {payload}")
    time.sleep(0.1)
    client.disconnect()  
    time.sleep(10)
                                                                                  # Sleep 10min imellem hver læsning                                                                                    #Inkrementer counter med 1, så der kan ses hvilken nummer måling man er på


