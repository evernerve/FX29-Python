import time
import os
import json
import logging
import csv

from lib.FX29Sensor import FX29Sensor, COUNT_MASK
from lib.plotter import plot_force_curve_from_csv

CALIBRATION_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "calibration_data.json")

def load_calibration(path=CALIBRATION_FILE):
    """Return (zero_offset, sensitivity), or None if there is no saved calibration."""
    try:
        with open(path) as file:
            data = json.load(file)
    except FileNotFoundError:
        return None
    zero_offset = data["zero_offset"]
    if zero_offset > COUNT_MASK:
        # Saved by an older version that kept the two status bits in the reading.
        zero_offset -= 0xC000
    return zero_offset, data["sensitivity_factor"]


def save_calibration(zero_offset, sensitivity, path=CALIBRATION_FILE):
    with open(path, "w") as file:
        json.dump({"zero_offset": zero_offset, "sensitivity_factor": sensitivity}, file)


def define_sampling_rate():
    default_sampling_rate = 0.1
    while True:
        try:
            sampling_rate_input = input(f"Enter the sampling rate in seconds (default is {default_sampling_rate}): ").strip()
            if sampling_rate_input.strip() == "":
                sampling_rate = default_sampling_rate
                logging.info(f"No input for sampling rate. Using default: {sampling_rate} seconds.")
                break
            sampling_rate = float(sampling_rate_input)
            if sampling_rate <= 0:
                raise ValueError("Sampling rate must be greater than zero.")
            logging.info(f"User set sampling rate to {sampling_rate} seconds.")
            break
        except ValueError as e:
            print("Invalid input. Please enter a valid positive number for the sampling rate.")
            logging.warning(f"Invalid sampling rate input: {sampling_rate_input}. Error: {e}")
    return sampling_rate

def log_force_data_to_csv(sensor, sampling_rate, filename):
    
    with open(filename, mode='w', newline='') as file:
        writer = csv.writer(file)
        
        # Write header if the file is empty
        if file.tell() == 0:
            writer.writerow(["Time (s)", "Force (N)"])
        
        # Continuous force reading and logging
        try:
            start = time.monotonic()
            while True:
                try:
                    force = sensor.read_force()
                    timestamp = round(time.monotonic() - start, 3)
                    if force is not None:
                        print(f"Force: {force:.2f} N at {timestamp:.2f} s")
                        writer.writerow([timestamp, force]) 
                        file.flush()
                    time.sleep(sampling_rate)
                except Exception as e:
                    logging.error(f"Error during force reading: {e}")
                    print("Error: " + str(e))
        except KeyboardInterrupt:
            logging.info("Program interrupted by the user.")
            print("\nProgram terminated by the user.")


def read_sensor_force(simulated=False, **hardware):
    logging.info("Program started.")

    # Sensor Address 
    default_address = 0x28
    address_input = input(f"Enter the I2C address in hex (if {hex(default_address)}, hit enter): ")
    if address_input.strip() == "":
        address_input = default_address
        logging.info(f"No input for given address. Using default: {hex(default_address)}.")
    else:
        try:
            address_input = int(address_input, 16)
            logging.info(f"User entered address: {hex(address_input)}.")
        except ValueError:
            logging.error("Invalid hex address entered for given address. Exiting.")
            print("Invalid hex address entered. Exiting...")
            return
    
    
   # Prompt user for the sampling rate
    sampling_rate = define_sampling_rate()
    
    # Initialize the sensor
    sensor = FX29Sensor(device_address=address_input, **hardware)
    logging.info(f"Sensor initialized at {hex(address_input)}.")


    # Calibrate the sensor (or not)
    user_input = input("calibrate the sensor? (yes/no): ").strip().lower()
    if user_input in ["yes", "y"]:
        logging.info("started calibrating the sensor...")
        apply_load = sensor.bus.hold if simulated else None
        while not sensor.calibrate(apply_load):
            logging.warning("Calibration failed. Trying again...")
            print("Calibration failed. Try again...")
        if simulated:
            sensor.bus.release()
        else:
            save_calibration(sensor.zero_offset, sensor.sensitivity)
        logging.info(f"Calibration successful. Setting the zero offset to {sensor.zero_offset} and sensitivity to {sensor.sensitivity}.")
    else:
        # A simulated sensor must not use the calibration of a real one.
        saved = sensor.bus.nominal_calibration() if simulated else load_calibration()
        if saved:
            sensor.zero_offset, sensor.sensitivity = saved
        else:
            print("No saved calibration: showing raw counts, not Newtons.")
        logging.info(f"Using zero_offset {sensor.zero_offset} and sensitivity {sensor.sensitivity}.")


    log_dir = "./logs"
    os.makedirs(log_dir, exist_ok=True)
    prefix = "simulated_" if simulated else ""
    csv_filepath = os.path.join(log_dir, prefix + "force_data.csv")
    log_force_data_to_csv(sensor, sampling_rate, csv_filepath)

    plot_path = os.path.join(log_dir, prefix + "force_data.png")
    title = "Force vs. Time (SIMULATED DATA)" if simulated else "Force vs. Time"
    plot_force_curve_from_csv(csv_filepath, plot_path, title)
