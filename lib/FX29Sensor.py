import logging
import time

# The top two bits of a reading are status bits; the other 14 are the bridge data.
COUNT_MASK = 0x3FFF
DIAGNOSTIC = 0b11

# EEPROM writes take about 15 ms; wait longer before the next step.
EEPROM_WAIT = 0.025


class FX29Sensor:
    """
    A class to communicate with the FX29 load cell using I2C.   

    """    

    def __init__(self, bus_number=1, device_address=0x28, register_addr=0x06,
                 bus=None, gpio=None):
        """
        Initialize the sensor.

        Args:

            bus_number (int): The I2C bus number (default is 1 for RaspPi).

            device_address (int): The I2C address of the sensor (default is 0x28).

            register_addr (int): The register address for force data (default is 0x06).

            bus: An SMBus-like object. Defaults to the real I2C bus.

            gpio: An RPi.GPIO-like module. Defaults to RPi.GPIO.

        """
        # Hardware libraries are imported here so the simulator runs without them.
        if bus is None:
            from lib.i2c_bus import I2CBus
            bus = I2CBus(bus_number)
        if gpio is None:
            import RPi.GPIO as gpio
        self.bus = bus
        self.gpio = gpio
        self.device_address = device_address
        self.register_addr = register_addr
        self.zero_offset = 0
        self.sensitivity = 1
        self.status = None  # status bits of the last reading
        self.power_pin = 4 # GPIO 4 (PIN 7)

        # Set up GPIO
        self.gpio.setmode(self.gpio.BCM)
        self.gpio.setup(self.power_pin, self.gpio.OUT)

    def read_raw_value(self):
        """
        Read the raw value from the FX29 sensor.

        Returns:
        
            int: The 14-bit bridge count (0 to 16383), status bits removed.
        
        """

        self.bus.read_byte(self.device_address)
        data = self.bus.read_i2c_block_data(self.device_address, self.register_addr, 2)  # Read 2 bytes from the device
        # print(data)
        high_byte = data[0]  # First byte (high byte)
        low_byte = data[1]   # Second byte (low byte)
        # print(f"High byte: {bin(high_byte)}, Low byte: {bin(low_byte)}")
        
        # Combine the two bytes into a 16-bit result
        raw_force = (high_byte << 8) | low_byte
        # print(raw_force)
        status = raw_force >> 14
        if status == DIAGNOSTIC and self.status != DIAGNOSTIC:
            logging.warning("Sensor at %s reports a diagnostic condition.", hex(self.device_address))
        self.status = status
        return raw_force & COUNT_MASK


    def calibrate(self, apply_load=None):
        """
        Calibrate the FX29 sensor. First, using no load, then applying a known force.

        Args:

            apply_load: Optional callback that receives the weight in Newtons.
                The simulator uses it to "place" the weight on the sensor.

        Returns:
            
            bool: True if calibration was successful, False otherwise.
        
        """

        input("Ensure the load cell is unloaded, then press Enter...")
        if apply_load:
            apply_load(0.0)
        self.zero_offset = self.read_raw_value()
        print(f"The zero offset is: {self.zero_offset}")
      
        known_weight = float(input("Apply a known weight (in Newtons!) and enter the value: "))
        input("Press Enter when the weight is stable...")
        if apply_load:
            apply_load(known_weight)
        loaded_value = self.read_raw_value()
        
        if loaded_value != self.zero_offset:
            self.sensitivity = known_weight / (loaded_value - self.zero_offset)
            print(f"Sensitivity: {self.sensitivity}")
            print("Load cell calibrated!")
            return True
        else:
            print("Error: Loaded value is the same as zero offset. Please try again.")
            return False



    def read_force(self):
        """
        Read the force value from the calibrated sensor.

        Returns:

            float: The calculated force in Newtons, or None if reading fails.
       
        """

        raw_value = self.read_raw_value()

        if raw_value is not None:

            force = (raw_value - self.zero_offset) * self.sensitivity
            

            return force

        return None

    

    



    # Changing the I2C address ----------------

    

    def power_up_sensor(self):
        """Power cycle the FX29 sensor."""
        
        self.gpio.output(self.power_pin, self.gpio.LOW)
        time.sleep(0.1) 
        self.gpio.output(self.power_pin, self.gpio.HIGH)  
        time.sleep(0.003)  # TE's note waits 3 ms; command mode must start within 6 ms
    

    def change_address(self, old_address, new_address):

        try:
            # Power up the sensor
            print("Powering up the sensor...")
            self.power_up_sensor()
            print("Sensor powered up.")

            # Step 1: Enter Command Mode
            print("Step 1: Entering command mode...")
            self.bus.write_i2c_block_data(old_address, 0xA0, [0x00, 0x00])
            time.sleep(0.01)
            print("Command mode entered.")

            # Step 2: Command to read EEPROM word 02
            print("Step 2: Sending command to read EEPROM word 02...")
            self.bus.write_i2c_block_data(old_address, 0x02, [0x00, 0x00])
            time.sleep(0.01)
            print("Command to read EEPROM word 02 sent.")

            # Step 3: Fetch EEPROM word 02
            print("Step 3: Fetching EEPROM word 02...")
            data = self.bus.fetch(old_address, 3)
            print(f"Received data: {[hex(b) for b in data]}")

            if data[0] != 0x5A:
                # Never write EEPROM based on a read that failed.
                print(f"Error: unexpected response byte {hex(data[0])}. Nothing was written.")
                return False
            print("EEPROM word 02 read successfully.")

            # Step 4: Modify Word 02
            print("Step 4: Modifying EEPROM word 02...")
            word_02 = (data[1] << 8) | data[2]  # data[0] is the response byte
            # Keep every bit except the address (9:3) and communication lock (12:10)
            new_word_02 = (word_02 & 0xE007) | (new_address << 3) | (0b011 << 10)
            print(f"Modified EEPROM word 02: {hex(new_word_02)}")

            # Step 5: Write new version of Word 02 to sensor EEPROM
            print("Step 5: Writing modified word 02 to EEPROM...")
            high_byte = (new_word_02 >> 8) & 0xFF
            low_byte = new_word_02 & 0xFF
            self.bus.write_i2c_block_data(old_address, 0x42, [high_byte, low_byte])
            time.sleep(EEPROM_WAIT)
            print("Modified word 02 written to EEPROM successfully.")

            # Step 6: Exit command mode & start normal operating mode
            print("Step 6: Exiting command mode and starting normal operation...")
            self.bus.write_i2c_block_data(old_address, 0x80, [0x00, 0x00])
            time.sleep(EEPROM_WAIT)  # the EEPROM signature is rewritten here
            print("Exited command mode. Sensor is now in normal operating mode.")
            
            # Power up the sensor
            print("Restarting the sensor...")
            self.power_up_sensor()
            print("Sensor restarted.")

            print(f"I2C address changed successfully from {hex(old_address)} to {hex(new_address)}.")
            return True


        except Exception as e:
            print(f"Error changing address: {e}")
            return False






