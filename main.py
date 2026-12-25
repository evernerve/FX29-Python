import argparse
import logging
import os

from lib.address_changer import change_sensor_address
from lib.signal_reader import read_sensor_force


def main():
    parser = argparse.ArgumentParser(description="FX29 force sensor manager")
    parser.add_argument("--simulate", action="store_true",
                        help="use a simulated sensor instead of I2C hardware")
    args = parser.parse_args()

    # Configure logging
    os.makedirs("logs", exist_ok=True)
    logging.basicConfig(
        filename=os.path.join("logs", "main.log"),
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )
    logging.info("Program started.")

    hardware = {}
    if args.simulate:
        from lib.simulator import SimulatedBus
        hardware = SimulatedBus().hardware()
        print("SIMULATION MODE: no hardware is used and all readings are simulated.")
        logging.info("Running with a simulated sensor.")

    print("Welcome to the Sensor Manager!")
    print("1. Change the I2C address of the sensor")
    print("2. Read force data from the sensor")
    print("3. Exit")

    while True:
        try:
            choice = input("Enter your choice (1/2/3): ").strip()
            if choice == "1":
                logging.info("User chose to change the sensor address.")
                change_sensor_address(**hardware)
                break
            elif choice == "2":
                logging.info("User chose to read force data.")
                read_sensor_force(simulated=args.simulate, **hardware)
                break
            elif choice == "3":
                logging.info("User exited the program.")
                print("Goodbye!")
                break
            else:
                print("Invalid choice. Please enter 1, 2, or 3.")
                logging.warning(f"Invalid menu choice: {choice}")
        except KeyboardInterrupt:
            print("\nGoodbye!")
            break
        except Exception as e:
            logging.error(f"An unexpected error occurred: {e}")
            print(f"An error occurred: {e}")
            break

if __name__ == "__main__":
    main()
