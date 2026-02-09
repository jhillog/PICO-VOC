from machine import Pin, I2C, SPI
import time
import sgp40 
from voc_algo1 import VocAlgorithm
from st7796 import ST7796
import framebuf
import network
import ntptime
import hashlib
import binascii
import secrets

time.sleep(5)

# Screen setup
spi = SPI(0, baudrate=40000000, sck=Pin(2), mosi=Pin(3))
tft = ST7796(spi, Pin(5, Pin.OUT), Pin(6, Pin.OUT), Pin(7, Pin.OUT))
tft.write_cmd(0x36)
tft.write_data(bytearray([0x28]))
tft.width = 480
tft.height = 320
tft.fill(0x0000)

# I2C sensor setup
i2c = I2C(0, sda=Pin(8), scl=Pin(9), freq=100000)
sensor = sgp40.SGP40(i2c)
algo = VocAlgorithm()

# Framebuffers
buffer = bytearray(92160)
fbuf = framebuf.FrameBuffer(buffer, 480, 96, framebuf.RGB565)
big_buffer = bytearray(92160)
big_fbuf = framebuf.FrameBuffer(big_buffer, 480, 96, framebuf.RGB565)
fbuf.fill(0x0000)
big_fbuf.fill(0x0000)

# LED
#led = Pin(16, Pin.OUT)

try:
    from secrets import WIFI_NETWORKS, SECRET_BASE32
except ImportError:
    print("ERROR: config.py not found!")
    print("Copy config.example.py to config.py and add your credentials")
    raise

# WiFi connection
def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.config(pm=0xa11140)
    
    # Try each network in order
    for network_config in WIFI_NETWORKS:
        ssid = network_config["ssid"]
        password = network_config["password"]
        
        print(f"Trying to connect to {ssid}...")
        wlan.connect(ssid, password)
        
        # Wait up to 10 seconds per network
        for _ in range(10):
            if wlan.status() >= 3:
                print(f"✓ Connected to {ssid}! IP: {wlan.ifconfig()[0]}")
                return True
            time.sleep(1)
        
        print(f"✗ Failed to connect to {ssid}")
        wlan.disconnect()
        time.sleep(1)
    
    print("ERROR: Could not connect to any WiFi network")
    return False

# NTP sync
if connect_wifi():
    print("Syncing time...")
    for attempt in range(5):
        try:
            ntptime.host = "pool.ntp.org"
            ntptime.settime()
            if time.time() > 1600000000:
                print("✓ Time synced!")
                break
        except Exception as e:
            print(f"Sync attempt {attempt+1} failed")
            time.sleep(2)

# HMAC-SHA1
def hmac_sha1(key, msg):
    block_size = 64
    
    if len(key) > block_size:
        key = hashlib.sha1(key).digest()
    if len(key) < block_size:
        key = key + b'\x00' * (block_size - len(key))
    
    ipad = bytearray(k ^ 0x36 for k in key)
    opad = bytearray(k ^ 0x5c for k in key)
    
    inner_hash = hashlib.sha1(bytes(ipad) + msg).digest()
    return hashlib.sha1(bytes(opad) + inner_hash).digest()

# Base32 decode
def base32_decode(base32_str):
    base32_str = base32_str.replace(" ", "").upper().rstrip("=")
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
    
    bits = ""
    for char in base32_str:
        if char in alphabet:
            val = alphabet.index(char)
            b = bin(val)[2:]
            bits += "0" * (5 - len(b)) + b
    
    byte_data = bytearray()
    for i in range(0, len(bits) - 7, 8):
        byte_data.append(int(bits[i:i+8], 2))
    
    return bytes(byte_data)

# TOTP generation
def get_totp(secret_base32):
    counter = time.time() // 30
    msg = counter.to_bytes(8, 'big')
    key = base32_decode(secret_base32)
    h = hmac_sha1(key, msg)
    
    offset = h[19] & 0x0f
    res = ((h[offset] & 0x7f) << 24 | (h[offset+1] & 0xff) << 16 |
           (h[offset+2] & 0xff) << 8 | (h[offset+3] & 0xff))
    
    return "{:06d}".format(res % 1000000)

# Initialize variables
last_counter = -1
count = 0
voc_index = 100
raw_signal = 0
current_voc = 100

# Warm up sensor
sensor.measure_raw(50, 25)
time.sleep(5)

# Main loop
while True:
#    led.toggle()
    
    # Read sensor every 5 iterations
    if count % 5 == 0:
        raw_signal = sensor.measure_raw(50, 25)
        voc_index = algo.process(raw_signal)
        current_voc = voc_index  
    
    # Get TOTP
    try:
        new_counter = time.time() // 30
        current_code = get_totp(SECRET_BASE32)
        
        if new_counter != last_counter:
            last_counter = new_counter
    except Exception as e:
        print(f"ERROR: {e}")
        current_code = "------"
    
    # Clear buffers
    fbuf.fill(0x0000)
    big_fbuf.fill(0x0000)
    
    # Determine color
    color = 0x07E0 if voc_index < 150 else (0xFFE0 if voc_index < 250 else 0xF800)
    
    # Draw text
    fbuf.text(str(current_voc), 0, 0, 0xFFFF)
    fbuf.text(str(raw_signal), 0, 8, 0xFFFF)
    fbuf.text(f"Code: {current_code}", 0, 16, 0xFFFF)
    
    #big buffer
    for y in range(24):
        for x in range(120):
            if fbuf.pixel(x, y):
                big_fbuf.fill_rect(x << 2, y << 2, 4, 4, color) 
    
    # Display
    tft.set_window(0, 0, 480, 96)
    tft.write_data(big_buffer)
    
    count += 1
    time.sleep(0.2) 
