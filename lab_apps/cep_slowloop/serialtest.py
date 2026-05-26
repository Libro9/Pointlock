import serial

ser = serial.Serial("COM4", baudrate=9600, timeout=0.1)


while True:
    ser.write( bytearray(str(0),'ascii') )
    ser.write( bytearray(str(2000),'ascii') )
    

