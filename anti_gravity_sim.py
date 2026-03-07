"""
Anti-gravity learning simulation (educational only).

This script models 1D vertical motion under:
1) Gravity acceleration g (m/s^2)
2) A user-controlled constant external force F (N), positive = upward

Physics assumptions:
- Newtonian mechanics (not full General Relativity)
- Point mass object
- Uniform gravity field
- No drag, no lift, no relativistic effects
- Euler integration for simple, readable numerics

Coordinate system:
- y is vertical position in meters, positive upward
- v is vertical velocity in m/s, positive upward
- gravity contributes acceleration a_gravity = -g
  (so g > 0 means normal downward gravity, g = 0 zero-g, g < 0 "negative gravity")
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass


@dataclass
class SimConfig:
    mass_kg: float = 1.0
    gravity_g: float = 9.81
    force_n: float = 0.0
    y0_m: float = 0.0
    v0_mps: float = 0.0
    dt_s: float = 0.1
    duration_s: float = 5.0


def acceleration(config: SimConfig) -> float:
    """Compute net vertical acceleration from force + gravity."""
    # F = m * a  => a_force = F/m
    a_force = config.force_n / config.mass_kg
    # Gravity is downward for positive g, so sign is negative in +upward axis.
    a_gravity = -config.gravity_g
    return a_force + a_gravity


def simulate(config: SimConfig) -> list[dict]:
    """Run Euler simulation and return time-series states."""
    states: list[dict] = []
    t = 0.0
    y = config.y0_m
    v = config.v0_mps
    a = acceleration(config)

    steps = int(config.duration_s / config.dt_s) + 1
    for _ in range(steps):
        states.append({"t": t, "y": y, "v": v, "a": a})
        # Euler update:
        # v_{n+1} = v_n + a * dt
        # y_{n+1} = y_n + v_{n+1} * dt
        v = v + a * config.dt_s
        y = y + v * config.dt_s
        t = t + config.dt_s

    return states


def print_summary(states: list[dict], label: str) -> None:
    print(f"\n=== {label} ===")
    print("time(s)   y(m)      v(m/s)    a(m/s^2)")
    print("----------------------------------------")
    for s in states[0:: max(1, len(states) // 8)]:
        print(f"{s['t']:6.2f}   {s['y']:8.3f}   {s['v']:8.3f}   {s['a']:8.3f}")
    last = states[-1]
    print("----------------------------------------")
    print(
        f"Final: t={last['t']:.2f}s, y={last['y']:.3f}m, "
        f"v={last['v']:.3f}m/s, a={last['a']:.3f}m/s^2"
    )


def run_single_case(args: argparse.Namespace) -> None:
    config = SimConfig(
        mass_kg=args.mass,
        gravity_g=args.gravity,
        force_n=args.force,
        y0_m=args.y0,
        v0_mps=args.v0,
        dt_s=args.dt,
        duration_s=args.duration,
    )
    states = simulate(config)
    print_summary(states, "Custom Simulation")

    # Interpret behavior for learning.
    a = states[0]["a"]
    if abs(a) < 1e-9:
        print("Interpretation: Net acceleration ~ 0, object moves at near-constant velocity.")
    elif a > 0:
        print("Interpretation: Net upward acceleration (anti-gravity-like effect in this model).")
    else:
        print("Interpretation: Net downward acceleration (normal gravity-dominant behavior).")


def run_examples() -> None:
    examples = [
        (
            "Earth gravity (g=9.81, no extra force)",
            SimConfig(mass_kg=1.0, gravity_g=9.81, force_n=0.0, y0_m=10.0, v0_mps=0.0),
        ),
        (
            "Reduced gravity (g=1.62, Moon-like)",
            SimConfig(mass_kg=1.0, gravity_g=1.62, force_n=0.0, y0_m=10.0, v0_mps=0.0),
        ),
        (
            "Near zero-g (g=0, no force)",
            SimConfig(mass_kg=1.0, gravity_g=0.0, force_n=0.0, y0_m=10.0, v0_mps=2.0),
        ),
        (
            "Negative gravity (g=-2.0, no force)",
            SimConfig(mass_kg=1.0, gravity_g=-2.0, force_n=0.0, y0_m=0.0, v0_mps=0.0),
        ),
    ]
    for label, config in examples:
        states = simulate(config)
        print_summary(states, label)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Educational anti-gravity simulation (1D vertical motion)."
    )
    p.add_argument("--mass", type=float, default=1.0, help="Object mass in kg.")
    p.add_argument("--gravity", type=float, default=9.81, help="Gravity g in m/s^2.")
    p.add_argument("--force", type=float, default=0.0, help="Constant external force in N (upward positive).")
    p.add_argument("--y0", type=float, default=0.0, help="Initial height in meters.")
    p.add_argument("--v0", type=float, default=0.0, help="Initial vertical velocity in m/s.")
    p.add_argument("--dt", type=float, default=0.1, help="Time step in seconds.")
    p.add_argument("--duration", type=float, default=5.0, help="Simulation duration in seconds.")
    p.add_argument(
        "--examples",
        action="store_true",
        help="Run built-in examples: normal, reduced, zero, and negative gravity.",
    )
    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if args.examples:
        run_examples()
    else:
        run_single_case(args)


if __name__ == "__main__":
    main()

