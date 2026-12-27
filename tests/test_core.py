from pathlib import Path

import pytest
import yaml

from hcygnus_modbus import explore
from hcygnus_modbus.homeassistant import build_package, render
from hcygnus_modbus.modbus import ModbusError
from hcygnus_modbus.registers import Register, build_blocks, load_registers

ROOT = Path(__file__).resolve().parents[1]


class FakeModbus:
    """Esclave simulé : seules les adresses présentes dans `mem` sont lisibles."""

    def __init__(self, mem):
        self.mem = mem
        self.calls = 0

    def read(self, table, address, count):
        self.calls += 1
        out = []
        for a in range(address, address + count):
            if (table, a) not in self.mem:
                raise ModbusError("illegal address", 2)
            out.append(self.mem[(table, a)])
        return out


def test_decode_signed_scaled():
    r = Register(key="t", name="t", type="int16", scale=0.1)
    assert r.decode([215]) == 21.5
    assert r.decode([0xFFF6]) == -1.0


def test_decode_bit_and_enum():
    assert Register(key="b", name="b", bit=3, component="binary_sensor").decode([0b1000]) is True
    r = Register(key="m", name="m", type="uint16", options={0: "Arrêt", 2: "Chaud"})
    assert r.decode([2]) == "Chaud"
    assert r.decode([9]).startswith("inconnu")


def test_int32_word_order():
    r = Register(key="c", name="c", type="uint32")
    assert r.decode([1, 2]) == 65538
    assert Register(key="c", name="c", type="uint32", word_order="little").decode([2, 1]) == 65538


def test_input_table_not_writable():
    with pytest.raises(ValueError):
        Register(key="x", name="x", table="input", writable=True)


def test_blocks_grouping():
    regs = [Register(key=f"r{a}", name="r", address=a) for a in (256, 257, 260, 300, 301)]
    regs.append(Register(key="d", name="d", type="int32", address=302))
    blocks = build_blocks(regs, max_gap=8)
    assert [(b.start, b.count) for b in blocks] == [(256, 5), (300, 4)]


def test_scan_bisects_around_holes():
    mem = {("holding", a): a * 10 for a in list(range(5)) + list(range(9, 16))}
    snap = explore.scan(FakeModbus(mem), ["holding:0-15"], chunk=16, out=None)
    assert sorted(a for _, a in snap) == list(range(5)) + list(range(9, 16))
    assert snap[("holding", 12)] == 120


def test_diff(tmp_path, capsys):
    mb = FakeModbus({("holding", 0): 1, ("holding", 1): 450})
    a = tmp_path / "a.csv"
    explore.scan(mb, ["holding:0-1"], 16, a)
    mb.mem[("holding", 1)] = 455
    b = tmp_path / "b.csv"
    explore.scan(mb, ["holding:0-1"], 16, b)
    explore.diff(a, b)
    out = capsys.readouterr().out
    assert "450 →    455" in out and "Δ=+5" in out


def test_find_candidates_prefers_tenths(tmp_path):
    snap = {("holding", 257): 452, ("holding", 258): 0xFFDD, ("holding", 900): 45, ("coil", 1): 1}
    c = explore.find_candidates(snap, 45.2, 0.3)
    assert (c[0][2], c[0][4]) == (257, 0.1)
    assert [x[2] for x in explore.find_candidates(snap, -3.5, 0.1)] == [258]
    # 45 (×1) est aussi à 0,2 de 45,2 : il est proposé, mais après
    assert 900 in [x[2] for x in c]


def test_find_reports_clusters(tmp_path, capsys):
    mb = FakeModbus({("holding", 256): 401, ("holding", 257): 452, ("holding", 258): 0xFFDD})
    out = tmp_path / "s.csv"
    explore.scan(mb, ["holding:256-258"], 16, out)
    explore.find(out, [40.1, 45.2, -3.5], 0.2)
    text = capsys.readouterr().out
    assert "256=40.1, 257=45.2, 258=-3.5" in text


def test_buttons_are_not_polled():
    regs = [
        Register(key="st", name="st", address=1283, type="uint16"),
        Register(key="go", name="go", component="button", address=1283, press_value=1),
    ]
    blocks = build_blocks(regs)
    assert [r.key for b in blocks for r in b.registers] == ["st"]


def test_button_needs_press_value_and_is_command_only():
    r = Register(key="go", name="Go", component="button", address=1282, press_value=0x8080)
    assert r.writable and r.is_command_only
    with pytest.raises(ValueError):
        Register(key="x", name="x", component="button")


# Relevé du 26/12/2026 sur une HCY171, PAC en chauffe (adresse → mot brut).
SITE = {0: 5920, 5: 9737, 256: 127, 258: 178, 260: 60, 262: 52, 515: 0, 768: 120, 770: 400, 1280: 257,
        1282: 33924, 1536: 400, 1537: 120, 1538: 400, 2048: 32896, 2049: 12593, 3331: 0, 3332: 0,
        3584: 22415, 3588: 28156}


def shipped():
    return load_registers(ROOT / "registers" / "hcygnus_tech.yaml")


def test_shipped_map_matches_site_reading():
    values = {r.key: r.decode([SITE[r.address]]) for r in shipped()
              if not r.is_command_only and r.address in SITE}
    assert values["setpoint_heating"] == values["setpoint_active"] == values["setpoint_heating_read"] == 40.0
    assert values["setpoint_cooling"] == values["setpoint_cooling_read"] == 12.0
    assert (values["water_in_temp"], values["water_out_temp"], values["outdoor_temp"]) == (12.7, 17.8, 5.2)
    assert values["unit_running"] and values["compressor1_on"] and values["pump_on"]
    assert not values["alarm_lockout"]


def test_shipped_commands_keep_documented_words():
    regs = {r.key: r for r in shipped()}
    assert (regs["cmd_start_heating"].address, regs["cmd_start_heating"].press_value) == (1282, 0x8080)
    assert (regs["cmd_start_cooling"].address, regs["cmd_start_cooling"].press_value) == (1282, 0x4040)
    assert (regs["cmd_stop"].address, regs["cmd_stop"].press_value) == (1280, 0x0001)


def test_ha_package_is_read_only_and_consistent():
    pkg = yaml.safe_load(render(build_package(shipped(), prefix="pac", unit=1, serial_port="/dev/x")))
    hub = pkg["modbus"][0]
    assert set(hub) & {"climates", "switches", "covers", "fans", "lights"} == set()
    assert hub["type"] == "serial" and hub["port"] == "/dev/x"
    sensors = {s["name"]: s for s in hub["sensors"]}
    assert sensors["pac_setpoint_heating"]["address"] == 770
    assert sensors["pac_water_in_temp"]["scale"] == 0.1 and sensors["pac_water_in_temp"]["precision"] == 1
    assert not any("cmd_" in name for name in sensors)
    binary = pkg["template"][0]["binary_sensor"]
    names = list(sensors) + [b["name"] for b in binary]
    assert len(names) == len(set(names))
    for b in binary:      # chaque bit s'appuie sur un mot réellement lu
        assert b["state"].split("'")[1].removeprefix("sensor.") in sensors


def test_ha_package_tcp_and_verified_only():
    pkg = build_package(shipped(), prefix="pac", unit=2, host="192.0.2.1", verified_only=True)
    hub = pkg["modbus"][0]
    assert (hub["type"], hub["host"], hub["port"]) == ("tcp", "192.0.2.1", 502)
    assert "baudrate" not in hub and "template" not in pkg
    assert {s["name"] for s in hub["sensors"]} == {f"pac_{r.key}" for r in shipped() if r.verified}


def test_dump_retries_and_reports(capsys):
    class Flaky(FakeModbus):
        def read(self, table, address, count):
            if self.calls % 2 == 0:
                self.calls += 1
                raise ModbusError("timeout")
            return super().read(table, address, count)

    regs = [r for r in shipped() if r.address in SITE]
    assert explore.dump(Flaky({("holding", a): v for a, v in SITE.items()}), regs) == 0
    out = capsys.readouterr().out
    assert "40.0 °C" in out and "illisible" not in out
    assert explore.dump(FakeModbus({}), regs[:1]) == 1
