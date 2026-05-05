# =============================
# Infrastructure Planner Backend
# =============================

# Converts the final test result into a dictionary/JSON format.
from dataclasses import dataclass, asdict

# Imports your real simulation functions from traffic_model.py.
from traffic_model import load_csv_row, run_simulation, summarize


# =============================
# Infrastructure Test Structure
# =============================

@dataclass
class InfrastructureTest:
    # Test name typed by the user in the UI.
    name: str

    # Selected intersection/location from the CSV.
    intersection: str

    # Selected infrastructure decision, such as add_lane or add_roundabout.
    change_type: str

    # Selected direction affected by the infrastructure change.
    direction: str = "all"

    # Selected traffic condition/scenario.
    scenario: str = "normal"

    # Simulation result before applying the infrastructure change.
    before_wait_time: float = 0.0

    # Simulation result after applying the infrastructure change.
    after_wait_time: float = 0.0

    # Number of vehicles served before the change.
    before_throughput: float = 0.0

    # Number of vehicles served after the change.
    after_throughput: float = 0.0

    # Estimated cost of the infrastructure option.
    cost_estimate_aed: float = 0.0

    # Percentage improvement after the change.
    improvement_percent: float = 0.0

    # Final recommendation based on improvement and cost.
    recommendation: str = "neutral"

    # Written explanation shown in the UI/report.
    ai_analysis: str = ""

    # Tracks whether the test is pending, running, or completed.
    status: str = "pending"


# =============================
# Cost Estimates
# =============================

COST_ESTIMATES = {
    "add_lane": 900000,
    "remove_lane": 300000,
    "add_bridge": 7500000,
    "add_underpass": 9500000,
    "add_roundabout": 2500000,
    "add_u_turn": 650000,
    "add_pedestrian_bridge": 1200000,
    "widen_road": 1800000,
}


# =============================
# Infrastructure Effect Logic
# =============================

def apply_infrastructure_change(north, south, east, west, change_type, direction):
    # These factors simulate the effect of each infrastructure decision.
    # A number below 1.0 means traffic pressure is reduced.
    # A number above 1.0 means traffic pressure becomes worse.
    improvement_factors = {
        "add_lane": 0.85,
        "remove_lane": 1.20,
        "add_bridge": 0.70,
        "add_underpass": 0.68,
        "add_roundabout": 0.78,
        "add_u_turn": 0.90,
        "add_pedestrian_bridge": 0.88,
        "widen_road": 0.80,
    }

    # Get the selected infrastructure factor.
    factor = improvement_factors.get(change_type, 1.0)

    # Store the current arrival rates in a dictionary.
    values = {
        "north": north,
        "south": south,
        "east": east,
        "west": west,
    }

    # If the user selects "all", apply the change to every direction.
    if direction == "all":
        for key in values:
            values[key] = values[key] * factor

    # Otherwise, apply the change only to the selected direction.
    else:
        values[direction] = values[direction] * factor

    # Return the updated four-direction traffic values.
    return values["north"], values["south"], values["east"], values["west"]


# =============================
# Recommendation Logic
# =============================

def calculate_recommendation(improvement_percent, cost):
    # Strong result and reasonable cost.
    if improvement_percent >= 30 and cost <= 3000000:
        return "strongly_recommended"

    # Good improvement.
    elif improvement_percent >= 15:
        return "recommended"

    # Small improvement.
    elif improvement_percent >= 5:
        return "neutral"

    # Little or no improvement.
    else:
        return "not_recommended"


# =============================
# AI Analysis Text
# =============================

def create_ai_analysis(test):
    # This creates the written explanation shown after the test runs.
    return (
        f"The infrastructure change '{test.change_type}' was tested at "
        f"{test.intersection} under the '{test.scenario}' scenario. "
        f"The average wait time changed from {test.before_wait_time:.2f} seconds "
        f"to {test.after_wait_time:.2f} seconds. "
        f"The improvement was {test.improvement_percent:.2f}%. "
        f"The estimated cost is AED {test.cost_estimate_aed:,.0f}. "
        f"The final recommendation is '{test.recommendation}'."
    )


# =============================
# Main Function Called by app.py
# =============================

def run_infrastructure_test(
    csv_file,
    name,
    intersection,
    change_type,
    direction,
    scenario,
    time_block,
    adaptive=True
):
    # Create a test object using the user selections from the UI.
    test = InfrastructureTest(
        name=name,
        intersection=intersection,
        change_type=change_type,
        direction=direction,
        scenario=scenario,
        status="running"
    )

    # Load original traffic values from the CSV.
    north, south, east, west = load_csv_row(
        csv_file,
        intersection,
        scenario,
        time_block
    )

    # Run the simulation BEFORE the infrastructure change.
    before_stats = run_simulation(
        north=north,
        south=south,
        east=east,
        west=west,
        adaptive=adaptive
    )

    # Convert raw before-simulation results into summary metrics.
    before_summary = summarize(before_stats)

    # Calculate average waiting time across all four directions.
    before_wait = (
        before_summary["avg_wait_north"] +
        before_summary["avg_wait_south"] +
        before_summary["avg_wait_east"] +
        before_summary["avg_wait_west"]
    ) / 4

    # Store total served vehicles before the infrastructure change.
    before_throughput = before_summary["total_served"]

    # Apply the selected infrastructure decision.
    new_north, new_south, new_east, new_west = apply_infrastructure_change(
        north,
        south,
        east,
        west,
        change_type,
        direction
    )

    # Run the simulation AFTER the infrastructure change.
    after_stats = run_simulation(
        north=new_north,
        south=new_south,
        east=new_east,
        west=new_west,
        adaptive=adaptive
    )

    # Convert raw after-simulation results into summary metrics.
    after_summary = summarize(after_stats)

    # Calculate average waiting time after the infrastructure change.
    after_wait = (
        after_summary["avg_wait_north"] +
        after_summary["avg_wait_south"] +
        after_summary["avg_wait_east"] +
        after_summary["avg_wait_west"]
    ) / 4

    # Store total served vehicles after the infrastructure change.
    after_throughput = after_summary["total_served"]

    # Convert minutes to seconds because your JSON schema says seconds.
    test.before_wait_time = before_wait * 60
    test.after_wait_time = after_wait * 60

    # Store throughput values.
    test.before_throughput = before_throughput
    test.after_throughput = after_throughput

    # Calculate improvement percentage.
    if test.before_wait_time > 0:
        test.improvement_percent = (
            (test.before_wait_time - test.after_wait_time)
            / test.before_wait_time
        ) * 100
    else:
        test.improvement_percent = 0

    # Add estimated infrastructure cost.
    test.cost_estimate_aed = COST_ESTIMATES.get(change_type, 0)

    # Generate final recommendation.
    test.recommendation = calculate_recommendation(
        test.improvement_percent,
        test.cost_estimate_aed
    )

    # Mark the test as completed.
    test.status = "completed"

    # Generate the explanation paragraph.
    test.ai_analysis = create_ai_analysis(test)

    # Return everything as a dictionary so Streamlit can display it as JSON.
    return asdict(test)