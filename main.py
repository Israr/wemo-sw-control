"""CLI to discover, set up, control and monitor WeMo switches via pywemo."""

import argparse
import getpass
import os
import sys
import time
from pathlib import Path

import pywemo

SETUP_AP_ADDRESS = "10.22.22.1"  # address of a WeMo in factory/setup (AP) mode
LAST_HOST_FILE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "wemo" / "last_host"


def load_last_host() -> str | None:
    try:
        return LAST_HOST_FILE.read_text().strip() or None
    except OSError:
        return None


def save_last_host(host: str) -> None:
    try:
        LAST_HOST_FILE.parent.mkdir(parents=True, exist_ok=True)
        LAST_HOST_FILE.write_text(host + "\n")
    except OSError:
        pass  # remembering is best-effort


def get_device(host: str | None, name: str | None, remember: bool = True):
    """Return a device by IP/hostname (--host), by name (--name), or the first discovered.

    With neither --host nor --name, the last used host is reused if there is one.
    """
    if not host and not name and remember:
        host = load_last_host()
        if host:
            print(f"Using last host {host}", file=sys.stderr)

    if host:
        url = pywemo.setup_url_for_address(host)
        if url is None:
            sys.exit(f"No WeMo device found at {host}")
        dev = pywemo.discovery.device_from_description(url)
    else:
        devices = pywemo.discover_devices()
        if not devices:
            sys.exit("No WeMo devices discovered. Try --host <ip>.")
        if name:
            matches = [d for d in devices if d.name.lower() == name.lower()]
            if not matches:
                sys.exit(f"No device named {name!r}. Found: {', '.join(d.name for d in devices)}")
            dev = matches[0]
        else:
            dev = devices[0]

    if remember:
        save_last_host(dev.host)
    return dev


def insight_info(dev) -> dict | None:
    """Refresh and return Insight power readings, or None if unsupported."""
    if not hasattr(dev, "update_insight_params"):
        return None
    dev.update_insight_params()
    return {
        "power_w": dev.current_power_watts,
        "today_kwh": dev.today_kwh,
        "standby": dev.standby_state,
    }


def fmt_state(dev) -> str:
    return "ON" if dev.get_state(force_update=True) else "OFF"


def cmd_discover(args):
    devices = pywemo.discover_devices()
    if not devices:
        print("No WeMo devices found.")
        return
    for dev in devices:
        print(f"{dev.name}\t{dev.model_name}\t{dev.serial_number}\t{dev.host}")


def cmd_setup(args):
    """Join a WeMo in setup mode to a Wi-Fi network (connect to its AP first)."""
    password = args.password or os.environ.get("WEMO_WIFI_PASSWORD") or getpass.getpass("Wi-Fi password: ")
    device = get_device(args.host or SETUP_AP_ADDRESS, None, remember=False)
    print(f"Configuring {device} for SSID {args.ssid!r} ...")
    device.setup(ssid=args.ssid, password=password)
    print("Done. Reconnect to your normal Wi-Fi and run `discover`.")


def cmd_status(args):
    dev = get_device(args.host, args.name)
    print(f"name:   {dev.name}")
    print(f"model:  {dev.model_name}")
    print(f"serial: {dev.serial_number}")
    print(f"state:  {fmt_state(dev)}")
    info = insight_info(dev)
    if info:
        print(f"standby: {info['standby']}")
        print(f"power:   {info['power_w']} W")
        print(f"today:   {info['today_kwh']} kWh")


def cmd_on(args):
    dev = get_device(args.host, args.name)
    dev.on()
    print(f"{dev.name}: {fmt_state(dev)}")


def cmd_off(args):
    dev = get_device(args.host, args.name)
    dev.off()
    print(f"{dev.name}: {fmt_state(dev)}")


def cmd_toggle(args):
    dev = get_device(args.host, args.name)
    dev.toggle()
    print(f"{dev.name}: {fmt_state(dev)}")


def cmd_rename(args):
    dev = get_device(args.host, args.name)
    old = dev.name
    dev.basicevent.ChangeFriendlyName(FriendlyName=args.new_name)
    print(f"Renamed {old!r} -> {dev.basicevent.GetFriendlyName()['FriendlyName']!r}")


def cmd_monitor(args):
    dev = get_device(args.host, args.name)
    print(f"Monitoring {dev.name} every {args.interval}s (Ctrl-C to stop)")
    n = 0
    try:
        while args.count is None or n < args.count:
            line = f"{time.strftime('%H:%M:%S')}  state={fmt_state(dev)}"
            info = insight_info(dev)
            if info:
                line += (
                    f"  standby={info['standby']}  power={info['power_w']} W"
                    f"  today={info['today_kwh']} kWh"
                )
            print(line, flush=True)
            n += 1
            if args.count is None or n < args.count:
                time.sleep(args.interval)
    except KeyboardInterrupt:
        print()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Control, set up and monitor WeMo switches.")
    # Target options are accepted both before and after the command. The
    # subcommand copies use SUPPRESS so they don't overwrite a value given first.
    parser.add_argument("--host", help="device IP/hostname (skips network discovery)")
    parser.add_argument("--name", help="device friendly name (when discovering)")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_target(p):
        p.add_argument("--host", default=argparse.SUPPRESS, help="device IP/hostname (skips network discovery)")
        p.add_argument("--name", default=argparse.SUPPRESS, help="device friendly name (when discovering)")

    sub.add_parser("discover", help="list WeMo devices on the network").set_defaults(func=cmd_discover)

    p = sub.add_parser("setup", help="join a device in setup mode to Wi-Fi")
    p.add_argument("--ssid", required=True, help="Wi-Fi network name")
    p.add_argument("--password", help="Wi-Fi password (or $WEMO_WIFI_PASSWORD, or prompted)")
    p.add_argument("--host", default=argparse.SUPPRESS, help=f"device address (default {SETUP_AP_ADDRESS})")
    p.set_defaults(func=cmd_setup)

    for cmd, func, help_ in [
        ("status", cmd_status, "show state and Insight power readings"),
        ("on", cmd_on, "turn the switch on"),
        ("off", cmd_off, "turn the switch off"),
        ("toggle", cmd_toggle, "toggle the switch"),
    ]:
        p = sub.add_parser(cmd, help=help_)
        add_target(p)
        p.set_defaults(func=func)

    p = sub.add_parser("rename", help="set the device's friendly name")
    add_target(p)
    p.add_argument("new_name", help="new friendly name")
    p.set_defaults(func=cmd_rename)

    p = sub.add_parser("monitor", help="poll state and power draw periodically")
    add_target(p)
    p.add_argument("--interval", type=float, default=5.0, help="seconds between polls (default 5)")
    p.add_argument("--count", type=int, help="stop after N polls (default: run until Ctrl-C)")
    p.set_defaults(func=cmd_monitor)

    return parser


def main():
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
