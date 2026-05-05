# =============================
# main.py
# Standalone test file for the traffic simulation model
# =============================

# Import functions from your traffic model file
from traffic_model import load_csv_row, run_simulation, summarize


# Path to your CSV dataset file
# This file contains traffic data for all locations, scenarios, and time blocks
CSV_FILE = "fake_traffic2.csv"


# =============================
# TEST INPUTS
# =============================

# These values simulate what the user would select in the Streamlit UI
intersection = "School_Zone"        # Location (e.g., School_Zone, City_Center, Highway_Exit)
scenario = "normal"                 # Traffic condition (e.g., normal, rain, accident)
time_block = "08:00-09:00"          # Specific hour of the day


# =============================
# LOAD DATA FROM CSV
# =============================

# This function retrieves the correct row from the dataset
# It returns 4 separate values (IMPORTANT: no more NS/EW combination)
# north, south, east, west = vehicles per minute
north, south, east, west = load_csv_row(
    CSV_FILE,
    intersection,
    scenario,
    time_block
)


# =============================
# DISPLAY INPUT DATA
# =============================

print("=== INPUT DATA ===")
print(f"Intersection: {intersection}")
print(f"Scenario: {scenario}")
print(f"Time block: {time_block}")

# Show traffic coming from each direction
print(f"North flow: {north}")
print(f"South flow: {south}")
print(f"East flow: {east}")
print(f"West flow: {west}")


# =============================
# BASELINE SIMULATION (FIXED SIGNALS)
# =============================

# Runs the simulation using traditional fixed-time traffic lights
baseline_stats = run_simulation(
    north,
    south,
    east,
    west,
    adaptive=False   # IMPORTANT: fixed signals
)

# Converts raw simulation output into readable metrics
baseline_summary = summarize(baseline_stats)


# =============================
# ADAPTIVE SIMULATION
# =============================

# Runs the simulation using adaptive signals
# Green time is adjusted based on queue lengths
adaptive_stats = run_simulation(
    north,
    south,
    east,
    west,
    adaptive=True    # IMPORTANT: adaptive logic enabled
)

# Convert results into metrics
adaptive_summary = summarize(adaptive_stats)


# =============================
# DISPLAY RESULTS
# =============================

print("\n=== BASELINE RESULTS ===")
print(baseline_summary)

print("\n=== ADAPTIVE RESULTS ===")
print(adaptive_summary)


# =============================
# PURPOSE OF THIS FILE
# =============================

# This file is used to:
# 1. Test the simulation independently (without Streamlit UI)
# 2. Debug CSV loading issues
# 3. Verify that adaptive signals improve performance
# 4. Ensure the 4-direction model (north, south, east, west) works correctly

# This is important for your report because:
# - It proves the simulation works before integration
# - It supports your testing methodology in Section 4