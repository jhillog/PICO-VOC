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
time.sleep(5)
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
current_voc = 100 # Default starting value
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


SSID = "Hill_house"
PASSWORD = "Braero817207!"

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
    addr = socket.getaddrinfo('0.0.0.0', 80)[0][-1]
    s = socket.socket()
    # THE FIX FOR EADDRINUSE:
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(addr)
    s.listen(1)
    s.setblocking(False) 
else:
    s = None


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

while True:
    led = machine.Pin(16, machine.Pin.OUT)
    led.toggle() # This will blink the tiny green light on the Pico every second
    raw_signal = sensor.measure_raw(50, 25) 
    voc_index = algo.process(raw_signal)
        # 3. Web Server Logic (ADD IT HERE)
    if s:
        try:
            cl, client_addr = s.accept()
        except OSError:
            cl = None

        if cl:
            try:
                cl.settimeout(0.5)
                request = b""
                try:
                    request = cl.recv(1024)
                except:
                    pass

                if not request or b"favicon.ico" in request:
                    cl.close()
                else:
                    response = get_html(current_voc, update_raw_voc(), last_save_time)
                    full_response = (
                        'HTTP/1.1 200 OK\r\n'
                        'Content-Type: text/html\r\n'
                        'Content-Length: ' + str(len(response)) + '\r\n'
                        'Connection: close\r\n'
                        '\r\n' + response
                    )
                    cl.sendall(full_response.encode('utf-8'))
                    time.sleep(0.1) 
                    cl.close()
                    print(f"Success: Served {client_addr}")

            except Exception as e: # <--- THIS must align with 'try:' above
                print(f"Error: {e}")
                try:
                    cl.close()
                except:
                    pass
    # D. Paste the Big Sticker to the Screen
    tft.set_window(0, 0, 480, 96)
    tft.write_data(big_buffer)

    count = count + 1
    time.sleep(.1)
    current_voc = update_air_quality()
    time.sleep(1)
    
    fbuf.fill(0x0000)
    big_fbuf.fill(0x0000)

    msg = (current_voc)
    if voc_index < 150: color = 0xE007 # Green in RGB565
    elif voc_index < 250: color = 0xE0FF # Yellow
    else: color = 0x00F8 # Red
        
    fbuf.text(str(msg), 0, 0, 0xFFFF)
    fbuf.text(str(raw_gas), 0, 8, 0xFFFF)
    fbuf.text(str(update_raw_voc()), 0, 16, 0xFFFF)
    for y in range(0, 24):
        for x in range(0, 120):
            # 2. Check the small buffer for a pixel
            if fbuf.pixel(x, y) > 0:
                # 3. Draw the big block using the VOC 'color' variable
                big_fbuf.fill_rect(x*4, y*4, 4, 4, color)

    time.sleep(1)





