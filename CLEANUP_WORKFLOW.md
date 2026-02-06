# PICO-VOC Cleanup Workflow & Checklist

## Project Overview

- **Platform**: MicroPython on Raspberry Pi Pico (RP2040)
- **Purpose**: Air quality monitoring (VOC index) with ST7796 display and WiFi web server
- **Constraints**: Limited memory, resource management critical

---

## Phase 1: Code Organization & Structure

### 1.1 Organize Imports

- [ ] Move all imports to the top of the file in logical groups:
  - Standard library imports (machine, time, socket, etc.)
  - Local module imports (sgp40, voc_algo1, st7796)
  - Conditional imports if any
- [ ] Remove duplicate imports
- [ ] Remove unused imports (currently all appear used, but verify)
- [ ] Add comments to separate import groups

### 1.2 Remove Sleep Delays from Import Phase

- [ ] Replace `time.sleep(1)` and `time.sleep(5)` scattered before initialization
- [ ] Move initial delays to after all hardware initialization is complete
- [ ] Document why delays are needed (sensor warm-up, display initialization, etc.)

### 1.3 Pin Configuration & Constants

- [ ] Create a dedicated configuration section at the top with all hardcoded values:

  ```py
  # Display pins (ST7796)
  SPI_CLK_KHZ = 40000000
  SPI_SCK_PIN = 2
  SPI_MOSI_PIN = 3
  CS_PIN = 5
  DC_PIN = 6
  RST_PIN = 7
  DISPLAY_WIDTH = 480
  DISPLAY_HEIGHT = 320
  DISPLAY_ROTATION_CMD = 0x28
  
  # I2C pins
  I2C_BUS = 0
  I2C_SDA = 8
  I2C_SCL = 9
  I2C_FREQ = 100000
  
  # LED pin
  LED_PIN = 16
  
  # WiFi
  SSID = "Hill_house"
  PASSWORD = "Braero817207!"  # TODO: Move to secrets.py or environment
  
  # VOC Thresholds
  VOC_GREEN_THRESHOLD = 150
  VOC_YELLOW_THRESHOLD = 250
  
  # Colors (RGB565)
  COLOR_BLACK = 0x0000
  COLOR_GREEN = 0x07E0
  COLOR_YELLOW = 0xFFE0
  COLOR_RED = 0xF800
  
  # Timings
  WIFI_TIMEOUT_SECONDS = 20
  HTTP_TIMEOUT_SECONDS = 0.5
  MAIN_LOOP_DELAY = 1.0
  ```

- [ ] Replace all magic numbers with named constants throughout the code

### 1.4 Global Variables Declaration

- [ ] Create a "Global State" section after constants with all module-level variables:
  - `sensor`
  - `algo`
  - `tft`
  - `s` (socket)
  - `current_voc`
  - `raw_gas`
  - `buffer`, `fbuf`
  - `big_buffer`, `big_fbuf`
  - `count`
  - `led`
- [ ] Initialize all globals to `None` or appropriate defaults
- [ ] Add comments explaining purpose of each global

---

## Phase 2: Hardware Initialization

### 2.1 Create Hardware Initialization Function

- [ ] Extract Display setup into `init_display()`:
  - SPI initialization
  - Pin setup
  - Display configuration
  - Window setup
  - Return: `tft` object
- [ ] Extract I2C initialization into `init_i2c()`:
  - Return: `i2c` object
- [ ] Extract Sensor initialization into `init_sensor()`:
  - Takes `i2c` as parameter
  - Set up SGP40
  - Warm up sensor with initial measurements
  - Initialize VOC Algorithm
  - Return: tuple `(sensor, algo)`
- [ ] Extract LED initialization into `init_led()`:
  - Return: `led` object
- [ ] Extract framebuffer setup into `init_framebuffers()`:
  - Create small and big framebuffers
  - Return: tuple `(fbuf, big_fbuf, buffer, big_buffer)`

### 2.2 Create Main Initialization Function

- [ ] Create `main_init()` that calls all individual init functions in correct order:

  ```python
  def main_init():
      tft = init_display()
      i2c = init_i2c()
      sensor, algo = init_sensor()
      led = init_led()
      fbuf, big_fbuf, _, _ = init_framebuffers()
      ip_address = connect_wifi()
      s = init_socket(ip_address)
      return {
          'tft': tft,
          'i2c': i2c,
          'sensor': sensor,
          'algo': algo,
          'led': led,
          'fbuf': fbuf,
          'big_fbuf': big_fbuf,
          's': s,
          'ip_address': ip_address
      }
  ```

---

## Phase 3: Credential Security

### 3.1 Externalize Credentials

- [ ] Create a `secrets.py.example` file:

  ```python
  SSID = "Your_WiFi_Name"
  PASSWORD = "Your_WiFi_Password"
  ```

- [ ] Create a `.gitignore` entry
- [ ] Modify main.py to import from secrets (with fallback):

  ```python
  try:
      from secrets import SSID, PASSWORD
  except ImportError:
      SSID = ""
      PASSWORD = ""
      # Handle error appropriately
  ```

- [ ] Document in README how to set up secrets.py

---

## Phase 4: Function Refactoring & Cleanup

### 4.1 Fix Variable Usage Issues

- [ ] **Bug**: `raw_gas` is assigned once but used later in display without updates
  - [ ] Decide: Should this track historical raw values? Current? Average?
  - [ ] Rename to clarify purpose (e.g., `raw_gas_history`, `last_raw_gas`)
  - [ ] Update in loop if needed

- [ ] **Bug/Confusion**: Both `current_voc` and `voc_index` track VOC
  - [ ] Consolidate variable names (choose one)
  - [ ] Update all references throughout code
  - [ ] Document the single source of truth

- [ ] **Issue**: `last_save_time` initialized but never updated
  - [ ] Determine when "baseline save" actually occurs
  - [ ] Update variable appropriately after save operations
  - [ ] Or rename if it represents something else

### 4.2 Refactor `update_air_quality()` Function

- [ ] Move color selection logic to separate function: `get_voc_color(index)`
- [ ] Simplify `update_air_quality()`:

  ```python
  def update_air_quality():
      raw_ticks = sensor.measure_raw(50, 25)
      voc_index = algo.process(raw_ticks)
      return voc_index
  ```

- [ ] Remove redundant color logic

### 4.3 Refactor `update_raw_voc()` Function

- [ ] This function is identical to `update_air_quality()` logic
- [ ] Consolidate or clarify difference between "raw" and "processed" VOC
- [ ] Consider: Is this measuring raw sensor ticks or different humidity sensor?
- [ ] Rename if it's not actually "raw VOC" (perhaps "raw_humidity" or "secondary_reading")

### 4.4 Create Utility Color Functions

- [ ] Create `get_voc_html_color(index)` → returns hex color string:

  ```python
  def get_voc_html_color(index):
      if index < 200:
          return "#00ff00"  # Green
      elif index < 300:
          return "#ffcc00"  # Yellow
      else:
          return "#ff0000"  # Red
  ```

- [ ] Create `get_voc_display_color(index)` → returns RGB565 color:

  ```python
  def get_voc_display_color(index):
      if index < 150:
          return COLOR_GREEN
      elif index < 250:
          return COLOR_YELLOW
      else:
          return COLOR_RED
  ```

- [ ] Update thresholds to use consistent values across both functions

### 4.5 Create HTML Response Helper

- [ ] The `get_html()` function is solid but could add docstring:

  ```python
  def get_html(voc_index, secondary_index, timestamp):
      """Generate HTML for web interface displaying air quality metrics."""
  ```

- [ ] Document what `index1` parameter represents (currently unclear)

---

## Phase 5: WiFi & Socket Management

### 5.1 Improve WiFi Connection Function

- [ ] Add docstring explaining retry logic
- [ ] Improve error messages:

  ```python
  def connect_wifi():
      """
      Connect to WiFi network.
      Returns IP address string on success, None on failure.
      """
      wlan = network.WLAN(network.STA_IF)
      wlan.active(True)
      wlan.config(pm=0xa11140)
      
      print(f"Connecting to {SSID}...")
      wlan.connect(SSID, PASSWORD)
      
      for attempt in range(WIFI_TIMEOUT_SECONDS):
          status = wlan.status()
          if status < 0 or status >= 3:  # 3 = STAT_GOT_IP
              break
          print(f"  Attempt {attempt + 1}/{WIFI_TIMEOUT_SECONDS}")
          time.sleep(1)
      
      if wlan.isconnected():
          ip = wlan.ifconfig()[0]
          print(f"Connected! IP: {ip}")
          return ip
      else:
          print("WiFi connection failed")
          return None
  ```

- [ ] Remove automatic hard reset on failure; let caller handle it

### 5.2 Create Socket Initialization Function

- [ ] Extract socket setup into `init_socket(ip_address)`:

  ```python
  def init_socket(ip_address):
      """
      Initialize socket for HTTP server.
      Returns socket object or None if initialization failed.
      """
      if not ip_address:
          return None
      
      try:
          addr = socket.getaddrinfo('0.0.0.0', 80)[0][-1]
          s = socket.socket()
          s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
          s.bind(addr)
          s.listen(1)
          s.setblocking(False)
          return s
      except Exception as e:
          print(f"Socket initialization failed: {e}")
          return None
  ```

### 5.3 Improve Socket Error Handling

- [ ] Create `handle_http_request(cl, client_addr)` function:
  - Encapsulates all try/except logic
  - Returns boolean for success/failure
  - Handles favicon gracefully
  - Proper cleanup on error

---

## Phase 6: Display & Rendering

### 6.1 Understand Display Operations

- [ ] Add comments explaining the "small sticker → big sticker" scaling:
  - Why 4x scaling?
  - Why two framebuffers instead of direct drawing?
  - Performance implications?
- [ ] Verify this is the most efficient approach for MicroPython resources

### 6.2 Create Display Update Function

- [ ] Extract display rendering into `update_display()`:

  ```python
  def update_display(tft, fbuf, big_fbuf, voc_index, raw_value):
      """Update display with current sensor readings."""
      # Clear buffers
      fbuf.fill(COLOR_BLACK)
      big_fbuf.fill(COLOR_BLACK)
      
      # Get color based on VOC index
      color = get_voc_display_color(voc_index)
      
      # Draw text to small buffer
      fbuf.text(str(voc_index), 0, 0, 0xFFFF)
      fbuf.text(str(raw_value), 0, 8, 0xFFFF)
      
      # Scale small buffer to big buffer
      for y in range(24):
          for x in range(120):
              if fbuf.pixel(x, y) > 0:
                  big_fbuf.fill_rect(x*4, y*4, 4, 4, color)
      
      # Write to display
      tft.set_window(0, 0, DISPLAY_WIDTH, 96)
      tft.write_data(big_buffer)
  ```

### 6.3 Optimize Display Rendering

- [ ] Consider: Is the pixel-by-pixel scaling necessary?
- [ ] Can framebuf features be used more efficiently?
- [ ] Document memory usage of two large buffers (92160 bytes each)
- [ ] Verify this doesn't cause out-of-memory issues during operation

---

## Phase 7: Main Loop Refactoring

### 7.1 Create Main Loop Function

- [ ] Extract main loop logic into `main_loop(state)`:

  ```python
  def main_loop(state):
      """
      Main sensor reading and web server loop.
      Args:
          state: Dictionary with tft, sensor, algo, led, s, etc.
      """
      while True:
          try:
              # Read sensor
              state['led'].toggle()
              voc_index = update_air_quality(state['sensor'], state['algo'])
              raw_value = update_raw_voc(state['sensor'])
              
              # Update display
              update_display(state['tft'], state['fbuf'], state['big_fbuf'], 
                           voc_index, raw_value)
              
              # Handle HTTP requests
              if state['s']:
                  handle_web_requests(state['s'], voc_index, raw_value)
              
              time.sleep(MAIN_LOOP_DELAY)
              
          except Exception as e:
              print(f"Main loop error: {e}")
              # Optionally attempt recovery
  ```

### 7.2 Consolidate Sleep Operations

- [ ] Currently `time.sleep(1)` appears twice per loop cycle
- [ ] Consolidate to single sleep at end of loop
- [ ] Document timing expectations for sensor readings

### 7.3 Handle Graceful Shutdown

- [ ] Implement cleanup if loop is interrupted:

  ```python
  try:
      main_loop(state)
  except KeyboardInterrupt:
      print("Shutdown requested")
      if state['s']:
          state['s'].close()
      # Additional cleanup
  ```

---

## Phase 8: Error Handling & Robustness

### 8.1 Add Try-Except Blocks

- [ ] Wrap sensor reading operations:

  ```python
  try:
      raw_signal = sensor.measure_raw(50, 25)
      voc_index = algo.process(raw_signal)
  except Exception as e:
      print(f"Sensor error: {e}")
      voc_index = current_voc  # Use last known value
  ```

### 8.2 Handle Missing Dependencies

- [ ] Test behavior if `sgp40` or `voc_algo1` import fails
- [ ] Add graceful fallback or clear error message

### 8.3 Monitor Memory

- [ ] Add periodic `gc.collect()` calls before critical operations
- [ ] Add memory monitoring during development:

  ```python
  import gc
  # In main loop:
  if count % 100 == 0:
      print(f"Free memory: {gc.mem_free()}")
  ```

- [ ] Verify large framebuffers don't cause heap fragmentation

### 8.4 Improve Exception Messages

- [ ] Replace broad `except:` blocks with specific exception types
- [ ] Add context to error messages (what operation failed)
- [ ] Log errors to help future debugging

---

## Phase 9: Documentation & Comments

### 9.1 Add Module Docstring

- [ ] Add at top of file:

  ```python
  """
  PICO-VOC Air Quality Monitor
  
  Monitors SGP40 VOC sensor via Raspberry Pi Pico with ST7796 display.
  Provides web interface for remote monitoring.
  
  Hardware:
  - SGP40 VOC sensor (I2C: SDA=GP8, SCL=GP9)
  - ST7796 320x480 display (SPI, pins as defined in constants)
  - Blue LED (GP16) for status indication
  
  WiFi: Configured via secrets.py (see secrets.py.example)
  """
  ```

### 9.2 Add Function Docstrings

- [ ] Every function needs docstring:

  ```python
  def function_name(param1, param2):
      """Brief description.
      
      Args:
          param1: Description of param1
          param2: Description of param2
          
      Returns:
          Description of return value
      """
  ```

### 9.3 Add Inline Comments

- [ ] Use comments to explain:
  - Why: Not just what the code does, but why it's done that way
  - Magic numbers and their meaning
  - Workarounds or known limitations
  - References to datasheets or external docs

### 9.4 Create README

- [ ] Document:
  - Setup instructions
  - Wiring diagram
  - How to configure WiFi (secrets.py)
  - Web interface usage
  - Pin assignments
  - Memory requirements
  - Known limitations/issues

---

## Phase 10: Testing & Validation

### 10.1 Functional Testing

- [ ] Test WiFi connection and web interface
- [ ] Verify sensor readings are reasonable
- [ ] Check display updates correctly
- [ ] Monitor LED blinking
- [ ] Test error conditions (disconnected sensor, WiFi failure, etc.)

### 10.2 Edge Cases

- [ ] Power cycle stability
- [ ] Long-running stability (24+ hours)
- [ ] WiFi reconnection after network dropout
- [ ] Memory stability (no growing leaks)
- [ ] Socket cleanup on abrupt disconnects

### 10.3 Performance Testing

- [ ] Measure loop cycle time
- [ ] Monitor memory usage over time
- [ ] Check CPU utilization
- [ ] Verify sensor reading frequency

---

## Priority Overview

### Critical (Do First)

- [ ] Phase 1: Code Organization
- [ ] Phase 3: Credential Security
- [ ] Phase 4.1: Fix Variable Issues
- [ ] Phase 5.1-5.2: WiFi/Socket Improvements

### High (Do Next)

- [ ] Phase 2: Refactor into Functions
- [ ] Phase 7: Main Loop Cleanup
- [ ] Phase 8: Error Handling

### Medium (Do After)

- [ ] Phase 4.2-4.5: Function Refactoring
- [ ] Phase 6: Display Optimization
- [ ] Phase 9: Documentation

### Lower (Polish)

- [ ] Phase 10: Testing & Validation
- [ ] README and examples
- [ ] Performance tuning

---

## Refactoring Checklist Summary

### Code Quality

- [ ] All imports organized and at top
- [ ] All constants defined in one place
- [ ] All globals declared in one place
- [ ] No duplicate code (especially color logic)
- [ ] Variable names clear and consistent

### Architecture

- [ ] Initialization separated from main loop
- [ ] Hardware setup in dedicated functions
- [ ] each responsibility in its own function
- [ ] Clean separation between setup, loop, and cleanup

### Robustness

- [ ] WiFi failures handled gracefully
- [ ] Socket errors caught and logged
- [ ] Sensor errors don't crash the program
- [ ] Memory monitored and cleaned periodically

### Documentation

- [ ] Module docstring present
- [ ] All functions documented
- [ ] Non-obvious code explained with comments
- [ ] Constants documented

### Security

- [ ] Credentials externalized
- [ ] secrets.py not committed to git
- [ ] secrets.py.example provided

---

## Notes

- MicroPython is resource-constrained; test frequently to monitor memory
- The large framebuffers (92KB each) are significant allocations
- Sensor warm-up period and algorithm state important for accuracy
- WiFi connection is most likely failure point; improve diagnostics
- Consider logging to file for historical analysis and debugging
