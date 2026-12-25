import csv
import logging

import matplotlib
matplotlib.use("Agg")  # only saves files, so no display is needed
import matplotlib.pyplot as plt


def plot_force_curve_from_csv(csv_file_path, output_image_path, title="Force vs. Time"):
    try:
        # Read data from the CSV file
        timestamps = []
        forces = []

        with open(csv_file_path, mode="r") as csv_file:
            csv_reader = csv.reader(csv_file)
            next(csv_reader)  # Skip header row
            for row in csv_reader:
                timestamps.append(float(row[0]))
                forces.append(float(row[1]))

        # Generate a plot
        plt.figure(figsize=(10, 6))
        plt.plot(timestamps, forces, label="Force (N)", color="blue")
        plt.xlabel("Time (s)")
        plt.ylabel("Force (N)")
        plt.title(title)
        plt.legend()
        plt.grid(True)

        # Save the plot as an image
        plt.savefig(output_image_path, dpi=150)
        print(f"Force curve saved as {output_image_path}")
        plt.close()

    except Exception as e:
        logging.error(f"Error while plotting force curve: {e}")
        print(f"Error while plotting force curve: {e}")
