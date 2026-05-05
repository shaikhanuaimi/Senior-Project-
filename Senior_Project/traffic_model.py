# imports:
import pandas as pd
import simpy
import random
from dataclasses import dataclass, field
from typing import Dict, List


# =============================
# Stats container
# =============================

@dataclass
class Stats:
    # Waiting time lists for each direction
    waits_north: List[float] = field(default_factory=list)
    waits_south: List[float] = field(default_factory=list)
    waits_east: List[float] = field(default_factory=list)
    waits_west: List[float] = field(default_factory=list)

    # Number of served vehicles per direction
    served_north: int = 0
    served_south: int = 0
    served_east: int = 0
    served_west: int = 0

    # Number of generated / arrived vehicles per direction
    generated_north: int = 0
    generated_south: int = 0
    generated_east: int = 0
    generated_west: int = 0

    # Maximum queue length per direction
    max_q_north: int = 0
    max_q_south: int = 0
    max_q_east: int = 0
    max_q_west: int = 0

    # History stores snapshots for animation
    history: List[Dict] = field(default_factory=list)


# =============================
# History recording
# =============================

def record_history(
    stats: Stats,
    env: simpy.Environment,
    q_north: simpy.Store,
    q_south: simpy.Store,
    q_east: simpy.Store,
    q_west: simpy.Store,
    phase: str,
):
    # This function saves a snapshot of the simulation at the current time.
    q_north_len = len(q_north.items)
    q_south_len = len(q_south.items)
    q_east_len = len(q_east.items)
    q_west_len = len(q_west.items)

    stats.history.append({
        "time": env.now,
        "q_north": q_north_len,
        "q_south": q_south_len,
        "q_east": q_east_len,
        "q_west": q_west_len,

        # These two are kept so your current app animation can still display queues.
        "q_ns": q_north_len + q_south_len,
        "q_ew": q_east_len + q_west_len,

        "phase": phase,
    })


# =============================
# Queue tracking
# =============================

def update_max_q(
    stats: Stats,
    q_north: simpy.Store,
    q_south: simpy.Store,
    q_east: simpy.Store,
    q_west: simpy.Store,
):
    # This keeps track of the largest queue seen in each direction.
    stats.max_q_north = max(stats.max_q_north, len(q_north.items))
    stats.max_q_south = max(stats.max_q_south, len(q_south.items))
    stats.max_q_east = max(stats.max_q_east, len(q_east.items))
    stats.max_q_west = max(stats.max_q_west, len(q_west.items))


# =============================
# Vehicle generator
# =============================

def vehicle_generator(env, queue, arrival_rate, direction, stats):
    # This function creates vehicles for one direction.
    arrival_rate = float(arrival_rate)

    if arrival_rate <= 0:
        return

    while True:
        interarrival = random.expovariate(arrival_rate)
        yield env.timeout(interarrival)

        arrival_time = env.now
        yield queue.put(arrival_time)

        if direction == "north":
            stats.generated_north += 1
            stats.max_q_north = max(stats.max_q_north, len(queue.items))
        elif direction == "south":
            stats.generated_south += 1
            stats.max_q_south = max(stats.max_q_south, len(queue.items))
        elif direction == "east":
            stats.generated_east += 1
            stats.max_q_east = max(stats.max_q_east, len(queue.items))
        elif direction == "west":
            stats.generated_west += 1
            stats.max_q_west = max(stats.max_q_west, len(queue.items))


# =============================
# Service during green phase
# =============================

def serve_green(
    env: simpy.Environment,
    queue: simpy.Store,
    green_time_min: float,
    service_time_min: float,
    direction: str,
    stats: Stats,
    q_north: simpy.Store,
    q_south: simpy.Store,
    q_east: simpy.Store,
    q_west: simpy.Store,
    phase_name: str,
    snapshot_step_min: float,
):
    green_end = env.now + green_time_min

    while env.now < green_end:
        record_history(stats, env, q_north, q_south, q_east, q_west, phase_name)
        update_max_q(stats, q_north, q_south, q_east, q_west)

        if len(queue.items) == 0:
            step = min(snapshot_step_min, green_end - env.now)
            if step > 0:
                yield env.timeout(step)
            continue

        if env.now + service_time_min > green_end:
            break

        arrival = yield queue.get()
        service_end = env.now + service_time_min

        while env.now < service_end:
            record_history(stats, env, q_north, q_south, q_east, q_west, phase_name)
            update_max_q(stats, q_north, q_south, q_east, q_west)

            step = min(snapshot_step_min, service_end - env.now)
            if step > 0:
                yield env.timeout(step)
            else:
                break

        wait = env.now - arrival

        if direction == "north":
            stats.waits_north.append(wait)
            stats.served_north += 1
        elif direction == "south":
            stats.waits_south.append(wait)
            stats.served_south += 1
        elif direction == "east":
            stats.waits_east.append(wait)
            stats.served_east += 1
        elif direction == "west":
            stats.waits_west.append(wait)
            stats.served_west += 1

    while env.now < green_end:
        record_history(stats, env, q_north, q_south, q_east, q_west, phase_name)
        update_max_q(stats, q_north, q_south, q_east, q_west)

        step = min(snapshot_step_min, green_end - env.now)
        if step > 0:
            yield env.timeout(step)
        else:
            break


# =============================
# Yellow phase
# =============================

def run_yellow(
    env: simpy.Environment,
    q_north: simpy.Store,
    q_south: simpy.Store,
    q_east: simpy.Store,
    q_west: simpy.Store,
    stats: Stats,
    yellow_min: float,
    snapshot_step_min: float,
):
    yellow_end = env.now + yellow_min

    while env.now < yellow_end:
        record_history(stats, env, q_north, q_south, q_east, q_west, "YELLOW")
        update_max_q(stats, q_north, q_south, q_east, q_west)

        step = min(snapshot_step_min, yellow_end - env.now)
        if step > 0:
            yield env.timeout(step)
        else:
            break


# =============================
# Traffic light controller
# =============================

def traffic_light(
    env,
    q_north,
    q_south,
    q_east,
    q_west,
    stats,
    base_green_s=30,
    yellow_s=5,
    service_s=2,
    adaptive=False,
    bonus_s=10,
    snapshot_step_s=2
):
    service_min = service_s / 60
    yellow_min = yellow_s / 60
    snapshot_step_min = snapshot_step_s / 60

    directions = [
        ("north", q_north),
        ("south", q_south),
        ("east", q_east),
        ("west", q_west),
    ]

    while True:
        queue_lengths = {
            "north": len(q_north.items),
            "south": len(q_south.items),
            "east": len(q_east.items),
            "west": len(q_west.items),
        }

        busiest_direction = max(queue_lengths, key=queue_lengths.get)

        for direction, queue in directions:
            green_s = base_green_s

            # Adaptive logic: give extra green time to the busiest direction.
            if adaptive and direction == busiest_direction:
                green_s += bonus_s
            elif adaptive:
                green_s -= bonus_s / 3

            green_s = max(5, green_s)
            phase_name = f"{direction.upper()}_GREEN"

            yield env.process(
                serve_green(
                    env,
                    queue,
                    green_s / 60,
                    service_min,
                    direction,
                    stats,
                    q_north,
                    q_south,
                    q_east,
                    q_west,
                    phase_name,
                    snapshot_step_min,
                )
            )

            yield env.process(
                run_yellow(
                    env,
                    q_north,
                    q_south,
                    q_east,
                    q_west,
                    stats,
                    yellow_min,
                    snapshot_step_min,
                )
            )


# =============================
# CSV loader
# =============================

def load_csv_row(csv_file, location, scenario, time_block):
    df = pd.read_csv(csv_file)

    df.columns = df.columns.str.strip()

    required_columns = [
        "location",
        "scenario",
        "time_block",
        "arrival_rate_north",
        "arrival_rate_south",
        "arrival_rate_east",
        "arrival_rate_west",
    ]

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"CSV is missing these columns: {missing_columns}")

    df["location"] = df["location"].astype(str).str.strip()
    df["scenario"] = df["scenario"].astype(str).str.strip()
    df["time_block"] = df["time_block"].astype(str).str.strip()

    row = df[
        (df["location"] == location) &
        (df["scenario"] == scenario) &
        (df["time_block"] == time_block)
    ]

    if row.empty:
        raise ValueError(
            f"No matching data found in CSV for location={location}, "
            f"scenario={scenario}, time_block={time_block}"
        )

    row = row.iloc[0]

    north = float(row["arrival_rate_north"])
    south = float(row["arrival_rate_south"])
    east = float(row["arrival_rate_east"])
    west = float(row["arrival_rate_west"])

    return north, south, east, west


# =============================
# Main simulation runner
# =============================

def run_simulation(north, south, east, west, sim_time=60, adaptive=False, seed=1):
    random.seed(seed)

    env = simpy.Environment()

    q_north = simpy.Store(env)
    q_south = simpy.Store(env)
    q_east = simpy.Store(env)
    q_west = simpy.Store(env)

    stats = Stats()

    env.process(vehicle_generator(env, q_north, north, "north", stats))
    env.process(vehicle_generator(env, q_south, south, "south", stats))
    env.process(vehicle_generator(env, q_east, east, "east", stats))
    env.process(vehicle_generator(env, q_west, west, "west", stats))

    env.process(
        traffic_light(
            env,
            q_north,
            q_south,
            q_east,
            q_west,
            stats,
            adaptive=adaptive
        )
    )

    env.run(until=sim_time)

    return stats


# =============================
# Summary metrics
# =============================

def _average(values):
    return sum(values) / len(values) if values else 0


def summarize(stats):
    total_arrived = (
        stats.generated_north +
        stats.generated_south +
        stats.generated_east +
        stats.generated_west
    )

    total_served = (
        stats.served_north +
        stats.served_south +
        stats.served_east +
        stats.served_west
    )

    return {
        "avg_wait_north": _average(stats.waits_north),
        "avg_wait_south": _average(stats.waits_south),
        "avg_wait_east": _average(stats.waits_east),
        "avg_wait_west": _average(stats.waits_west),

        "max_q_north": stats.max_q_north,
        "max_q_south": stats.max_q_south,
        "max_q_east": stats.max_q_east,
        "max_q_west": stats.max_q_west,

        "served_north": stats.served_north,
        "served_south": stats.served_south,
        "served_east": stats.served_east,
        "served_west": stats.served_west,

        "generated_north": stats.generated_north,
        "generated_south": stats.generated_south,
        "generated_east": stats.generated_east,
        "generated_west": stats.generated_west,

        "total_arrived": total_arrived,
        "total_served": total_served,
    }
