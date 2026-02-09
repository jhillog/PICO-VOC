from machine import Pin, I2C
import time
import sgp40 
from voc_algo1 import VocAlgorithm
import struct
time.sleep(1)
from st7796 import ST7796
import framebuf
import network
import socket
import gc
import ntptime
import hashlib
import binascii
import secrets

time.sleep(5)

try:
    from config import WIFI_SSID, WIFI_PASSWORD, TOTP_SECRET
except ImportError:
    print("ERROR: config.py not found!")
    print("Copy config.example.py to config.py and add your credentials")
    raise

#screen setup
spi = machine.SPI(0, baudrate=40000000, sck=machine.Pin(2), mosi=machine.Pin(3))
cs = machine.Pin(5, machine.Pin.OUT)
dc = machine.Pin(6, machine.Pin.OUT)
rst = machine.Pin(7, machine.Pin.OUT)
tft = ST7796(spi, cs, dc, rst)

tft.write_cmd(0x36)
tft.write_data(bytearray([0x28]))
tft.width = 480
tft.height = 320

# Initialize I2C (Bus 0, SDA=GP8, SCL=GP9)
i2c = I2C(0, sda=Pin(8), scl=Pin(9), freq=100000)

# Initialize the sensor
sensor = sgp40.SGP40(i2c)
raw = sensor.measure_raw()
algo = VocAlgorithm()
raw_gas = sensor.measure_raw()
last_save_time = time.time()
s = None

time.sleep(1)

tft.fill(0x0000)
# --- 1. Create Small Sticker (Source) ---
buffer = bytearray(92160)
fbuf = framebuf.FrameBuffer(buffer, 480, 96, framebuf.RGB565)
# --- 2. Create Big Sticker (Destination) ---
big_buffer = bytearray(92160)
big_fbuf = framebuf.FrameBuffer(big_buffer, 480, 96, framebuf.RGB565)
count = 0

fbuf.fill(0x0000)
big_fbuf.fill(0x0000)

def update_air_quality():
    # If 'algo' is defined outside this function, 
    # you might need to call 'global algo' or pass it as an argument
    raw_ticks = sensor.measure_raw(50, 25)
    index = algo.process(raw_ticks)
    
    # Example logic for your ST7796 display color
    if index < 150:
        color = 0x07E0 # Green in RGB565
    elif index < 250:
        color = 0xFFE0 # Yellow
    else:
        color = 0xF800 # Red
        
    # display.text(f"VOC: {index}", x, y, color)
    return index

def update_raw_voc():
    index1 = sensor.measure_raw(50, 25)
    if index1 < 150:
        color = 0x07E0 # Green in RGB565
    elif index1 < 250:
        color = 0xFFE0 # Yellow
    else:
        color = 0xF800 # Red
        
    return index1

# --- 1. WiFi Connection ---
def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    # Disable power management for a more stable connection
    # (0xa11140 is the magic hex code for 'Power Management Off')
    wlan.config(pm=0xa11140) 
    
    print(f"Connecting to {SSID}...")
    wlan.connect(SSID, PASSWORD)
    # Wait up to 20 seconds
    for _ in range(20):
        status = wlan.status()
        if status < 0 or status >= 3: # 3 = STAT_GOT_IP
            break
        print("Waiting for WiFi...")
        time.sleep(1)
    
    if wlan.isconnected():
        ip = wlan.ifconfig()[0]
        print(f"Connected! IP: {ip}")
        return ip
    else:
        # If it fails, we wait 5 seconds and reset the whole Pico
        print("WiFi Failed. Hard resetting in 5 seconds...")
        time.sleep(5)
        
# --- 2. Initialize Hardware & Memory ---
ip_address = connect_wifi()

if ip_address:
    print("Syncing time...")
    for attempt in range(5):  # Try 5 times
        try:
            ntptime.host = "pool.ntp.org"  # Try pool.ntp.org instead
            ntptime.settime()
            
            # Verify it worked
            current_time = time.time()
            print(f"Time synced! Current timestamp: {current_time}")
            
            # Unix time should be > 1,600,000,000 (year 2020+)
            if current_time > 1600000000:
                print("✓ Time looks correct!")
                break
            else:
                print(f"✗ Time seems wrong (too small): {current_time}")
        except Exception as e:
            print(f"Time sync attempt {attempt+1} failed: {e}")
            time.sleep(2)
    
    # Final check
    if time.time() < 1600000000:
        print("WARNING: Time sync failed! TOTP won't work correctly.")

def get_html(index, index1, last_save):
    # Convert the raw seconds into a readable tuple
    import time
    t = time.localtime(last_save)
    time_str = "{:02d}:{:02d}:{:02d}".format(t[3], t[4], t[5])
    
    # Color logic for VOC Index
    color_voc = "#00ff00" if index < 200 else "#ffcc00" if index < 300 else "#ff0000"
    
    # Color logic for Secondary Index (example: Humidity)
    # Green between 30-60%, Yellow otherwise
    color_sec = "#00ff00" if 30 <= index1 <= 60 else "#ffcc00"
    
    return f"""<!DOCTYPE html>
    <html>
        <head>
            <meta http-equiv="refresh" content="5">
            <style>
                body {{ font-family: sans-serif; text-align: center; background: #222; color: white; padding-top: 50px; }}
                .container {{ display: flex; justify-content: center; gap: 20px; flex-wrap: wrap; }}
                .card {{ 
                    background: #333; 
                    padding: 30px; 
                    border-radius: 20px; 
                    display: inline-block; 
                    min-width: 250px;
                    border-bottom: 8px solid; /* Use bottom border for a sleek look */
                    box-shadow: 0 10px 30px rgba(0,0,0,0.5); 
                }}
                .voc-card {{ border-color: {color_voc}; }}
                .sec-card {{ border-color: {color_sec}; }}
                
                h1 {{ font-size: 80px; margin: 10px 0; }}
                .voc-val {{ color: {color_voc}; }}
                .sec-val {{ color: {color_sec}; }}
                
                .shop-name {{ font-size: 24px; color: #aaa; text-transform: uppercase; letter-spacing: 2px; margin-bottom: 20px; }}
                .label {{ font-size: 18px; color: #eee; margin-bottom: 0; }}
                .unit {{ font-size: 14px; color: #888; margin-top: 0; text-transform: uppercase; }}
                .meta {{ font-size: 14px; color: #666; margin-top: 30px; width: 100%; }}
            </style>
        </head>
        <body>
            <div class="shop-name">Light Rae Customs</div>
            
            <div class="container">
                <div class="card voc-card">
                    <p class="label">Air Quality</p>
                    <h1 class="voc-val">{index}</h1>
                    <p class="unit">VOC Index</p>
                </div>

                <div class="card sec-card">
                    <p class="label">Air Quality</p>
                    <h1 class="sec-val">{index1}</h1>
                    <p class="unit">Raw Value</p>
                </div>
            </div>

            <div class="meta">Last Baseline Save: {time_str}</div>
        </body>
    </html>"""# --- 4. Main Loop ---
print("System running. Access the site via your browser.")

# 1. DIY HMAC-SHA1 (since 'import hmac' failed)
def hmac_sha1(key, msg):
    block_size = 64
    
    # 1. Shorten key if needed
    if len(key) > block_size:
        key = hashlib.sha1(key).digest()
        
    # 2. Pad key if needed
    if len(key) < block_size:
        key = key + b'\x00' * (block_size - len(key))
    
    # 3. Create pads
    ipad = bytearray(block_size)
    opad = bytearray(block_size)
    for i in range(block_size):
        ipad[i] = key[i] ^ 0x36
        opad[i] = key[i] ^ 0x5c
    
    # 4. FORCE CONVERSION to bytes before hashing
    # (This is likely where the previous version failed)
    inner_data = bytes(ipad) + msg
    inner_hash = hashlib.sha1(inner_data).digest()
    
    outer_data = bytes(opad) + inner_hash
    return hashlib.sha1(outer_data).digest()

# Use the hex you just extracted
def base32_decode(base32_str):
    """Decode base32 string to bytes"""
    base32_str = base32_str.replace(" ", "").upper().rstrip("=")
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
    
    bits = ""
    for char in base32_str:
        if char in alphabet:
            val = alphabet.index(char)
            # Convert to 5-bit binary string, manual padding
            b = bin(val)[2:]  # Remove '0b' prefix
            b = "0" * (5 - len(b)) + b  # Pad to 5 bits
            bits += b
    
    byte_data = bytearray()
    for i in range(0, len(bits) - 7, 8):
        byte_data.append(int(bits[i:i+8], 2))
    
    return bytes(byte_data)

def get_totp(SECRET_BASE32):
    now = time.time()
    counter = now // 30  # Change this line!
    msg = counter.to_bytes(8, 'big')
    
    key = base32_decode(SECRET_BASE32)
    h = hmac_sha1(key, msg)
    
    offset = h[19] & 0x0f
    res = (h[offset] & 0x7f) << 24 | (h[offset+1] & 0xff) << 16 | \
          (h[offset+2] & 0xff) << 8 | (h[offset+3] & 0xff)
    
    return "{:06d}".format(res % 1000000)

#led = machine.Pin(16, machine.Pin.OUT)  # Move outside loop
last_counter = -1

while True:
#    led.toggle()
    
    # Only read sensor every 5 loops instead of every loop
    if count % 5 == 0:
        raw_signal = sensor.measure_raw(50, 25) 
        voc_index = algo.process(raw_signal)
        current_voc = update_air_quality()
    
    try:
        now_seconds = time.time()
        new_counter = now_seconds // 30
        current_code = get_totp(SECRET_BASE32)
        
        if new_counter != last_counter:
            print(f"*** UPDATING! Code: {current_code} ***")
            last_counter = new_counter
            
    except Exception as e:
        print(f"ERROR: {e}")
    
    # Draw display
    fbuf.fill(0x0000)
    big_fbuf.fill(0x0000)
    
    if voc_index < 150: 
        color = 0xe007
    elif voc_index < 250: 
        color = 0xe0ff
    else: 
        color = 0xF800
    
    #fbuf.text(f"{current_voc}", 0, 0, 0xFFFF)
    fbuf.text(f"{raw_signal}", 0, 0, 0xFFFF)
    fbuf.text(f"Code: {current_code}", 0, 16, 0xFFFF)
    
    for y in range(0, 24):
        for x in range(0, 120):
            if fbuf.pixel(x, y) > 0:
                big_fbuf.fill_rect(x*4, y*4, 4, 4, color)
    
    tft.set_window(0, 0, 480, 96)
    tft.write_data(big_buffer)
    
    count = count + 1
    time.sleep(0.3)  # Faster loop = quicker response