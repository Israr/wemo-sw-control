# wemo

Small CLI built on [pywemo](https://github.com/pywemo/pywemo) to set up, control and monitor Belkin WeMo switches (including Insight power monitoring).

## Install

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```sh
uv sync
```

## Usage

```sh
uv run main.py <command> [options]
```

| Command    | Description                                         |
|------------|-----------------------------------------------------|
| `discover` | List WeMo devices found on the network              |
| `setup`    | Join a device in setup mode to your Wi-Fi           |
| `status`   | Show name, model, serial, on/off state, Insight power |
| `on`       | Turn the switch on                                  |
| `off`      | Turn the switch off                                 |
| `toggle`   | Toggle the switch                                   |
| `rename`   | Set the device's friendly name                      |
| `monitor`  | Poll state and power draw periodically             |

`status`, `on`, `off`, `toggle`, `rename` and `monitor` accept:

- `--host <ip>` – talk to a device directly (skips discovery)
- `--name <name>` – pick a discovered device by friendly name (defaults to the first one found)

### Setting up a new device

1. Put the WeMo in setup mode and connect your computer to its Wi-Fi access point.
2. Run:

   ```sh
   uv run main.py setup --ssid MyNetwork
   ```

   The password is read from `--password`, `$WEMO_WIFI_PASSWORD`, or an interactive prompt (preferred, to keep it out of shell history). The device is contacted at `10.22.22.1` unless you pass `--host`.
3. Reconnect to your normal Wi-Fi and run `uv run main.py discover`.

### Examples

```sh
uv run main.py discover
uv run main.py status --host 192.168.128.197
uv run main.py on --name "Desk Lamp"
uv run main.py rename --host 192.168.128.197 "Desk Lamp"
uv run main.py monitor --host 192.168.128.197 --interval 2 --count 30
```

Power readings (`standby`, `power`, `today`) are shown only for Insight-capable switches.
