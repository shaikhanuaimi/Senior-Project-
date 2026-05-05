# Imports:
import pandas as pd  # pandas is used to build the training dataset.
from sklearn.linear_model import LinearRegression  # LinearRegression is the simple ML support model.

from traffic_model import load_csv_row, run_simulation, summarize
# load_csv_row:
# reads one row from fake_traffic2.csv.

# run_simulation:
# runs the SimPy simulation.

# summarize:
# converts simulation output into readable metrics.


# =============================
# Infrastructure code converter
# =============================

def infrastructure_code(change_type):
    # This converts infrastructure decisions into numbers for the ML model.

    options = [
        "add_lane",
        "remove_lane",
        "add_bridge",
        "add_underpass",
        "add_roundabout",
        "add_u_turn",
        "add_pedestrian_bridge",
        "widen_road"
    ]

    return options.index(change_type)

    # Example:
    # add_lane = 0
    # remove_lane = 1
    # add_bridge = 2


# =============================
# Training data generation
# =============================

def generate_training_data(csv_file):
    # This function creates training data from the simulation.

    locations = [
        "School_Zone",
        "City_Center",
        "Residential_Area",
        "Highway_Exit"
    ]

    scenarios = [
        "normal",
        "peak_morning",
        "peak_evening",
        "rain",
        "sandstorm",
        "accident",
        "event",
        "construction"
    ]

    time_blocks = [
        "00:00-01:00","01:00-02:00","02:00-03:00","03:00-04:00",
        "04:00-05:00","05:00-06:00","06:00-07:00","07:00-08:00",
        "08:00-09:00","09:00-10:00","10:00-11:00","11:00-12:00",
        "12:00-13:00","13:00-14:00","14:00-15:00","15:00-16:00",
        "16:00-17:00","17:00-18:00","18:00-19:00","19:00-20:00",
        "20:00-21:00","21:00-22:00","22:00-23:00","23:00-00:00"
    ]

    changes = [
        "add_lane",
        "remove_lane",
        "add_bridge",
        "add_underpass",
        "add_roundabout",
        "add_u_turn",
        "add_pedestrian_bridge",
        "widen_road"
    ]

    rows = []

    # Loop through every location, scenario, time block, and infrastructure change.
    for location in locations:
        for scenario in scenarios:
            for block in time_blocks:

                try:
                    north, south, east, west = load_csv_row(
                        csv_file,
                        location,
                        scenario,
                        block
                    )

                    # load_csv_row now returns four directions.

                except ValueError:
                    continue

                    # If a row is missing from the CSV:
                    # skip it instead of crashing the whole app.

                for change in changes:

                    stats = run_simulation(
                        north,
                        south,
                        east,
                        west,
                        adaptive=True
                    )

                    # Runs simulation using direction-based values.

                    summary = summarize(stats)

                    avg_wait = (
                        summary["avg_wait_north"] +
                        summary["avg_wait_south"] +
                        summary["avg_wait_east"] +
                        summary["avg_wait_west"]
                    ) / 4

                    # Average wait:
                    # combines all four directions into one ML target value.

                    rows.append({
                        "north": north,
                        "south": south,
                        "east": east,
                        "west": west,
                        "change_code": infrastructure_code(change),
                        "avg_wait": avg_wait
                    })

    return pd.DataFrame(rows)


# =============================
# Model training
# =============================

def train_model(csv_file):
    # This trains the linear regression model.

    df = generate_training_data(csv_file)

    X = df[["north", "south", "east", "west", "change_code"]]
    y = df["avg_wait"]

    model = LinearRegression()
    model.fit(X, y)

    return model


# =============================
# Waiting time prediction
# =============================

def predict_wait(model, north, south, east, west, change_type):
    # This predicts average waiting time for one selected case.

    df = pd.DataFrame([{
        "north": north,
        "south": south,
        "east": east,
        "west": west,
        "change_code": infrastructure_code(change_type)
    }])

    return model.predict(df)[0]