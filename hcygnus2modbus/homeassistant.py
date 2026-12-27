"""Génère un package Home Assistant (intégration Modbus native) depuis la table de registres.

Le fichier ne contient que des capteurs : rien n'écrit dans la PAC.
"""
from __future__ import annotations

from collections.abc import Iterable

import yaml

from .registers import Register

SCAN_VALUES = 30   # secondes : températures, consignes, compteurs
SCAN_WORDS = 10    # secondes : états, relais, alarmes

HEADER = """\
# PAC MTA HCygnus Tech - LECTURE SEULE, généré par `hcygnus2modbus ha`.
# À copier dans le dossier packages/ de Home Assistant, puis redémarrer Home Assistant.
# Intégration Modbus native : ni broker MQTT, ni passerelle logicielle.
"""


def _clean(**items) -> dict:
    return {k: v for k, v in items.items() if v is not None}


def build_package(registers: Iterable[Register], *, prefix: str, unit: int, serial_port: str | None = None,
                  host: str | None = None, tcp_port: int = 502, baudrate: int = 9600, parity: str = "N",
                  verified_only: bool = False) -> dict:
    regs = [r for r in registers if not r.is_command_only and (r.verified or not verified_only)]
    unsupported = [r.key for r in regs if r.table != "holding"]
    if unsupported:
        raise ValueError(f"seuls les registres holding sont pris en charge : {unsupported}")

    sensors: list[dict] = []
    status = {r.address for r in regs if r.bit is not None}
    words: dict[int, str] = {}      # adresse → nom du capteur « mot brut »

    def add(name: str, reg: Register, scan: int, **extra) -> None:
        sensors.append(_clean(name=name, unique_id=name, device_address=unit, address=reg.address,
                              input_type="holding", **extra, scan_interval=scan))

    for r in (r for r in regs if r.bit is None):
        name = f"{prefix}_{r.key}"
        is_word = r.type == "uint16" and r.unit is None
        if is_word:
            words[r.address] = name
        decimals = len(f"{r.scale:g}".partition(".")[2])
        add(name, r, SCAN_WORDS if r.address in status else SCAN_VALUES, data_type=r.type,
            swap="word" if r.width == 2 and r.word_order == "little" else None,
            scale=r.scale if r.scale != 1 else None, offset=r.offset or None,
            precision=decimals or None, unit_of_measurement=r.unit,
            device_class=r.device_class, state_class=r.state_class)

    binary: list[dict] = []
    for r in (r for r in regs if r.bit is not None):
        if r.address not in words:
            words[r.address] = f"{prefix}_word_{r.address}"
            add(words[r.address], r, SCAN_WORDS, data_type="uint16")
        source, name = f"sensor.{words[r.address]}", f"{prefix}_{r.key}"
        binary.append(_clean(
            name=name, unique_id=name, device_class=r.device_class,
            availability=f"{{{{ has_value('{source}') }}}}",
            state=f"{{{{ states('{source}') | int(0) | bitwise_and({1 << r.bit}) > 0 }}}}",
        ))

    hub: dict = {"name": prefix}
    if host:
        hub.update(type="tcp", host=host, port=tcp_port)
    else:
        hub.update(type="serial", method="rtu", port=serial_port, baudrate=baudrate, bytesize=8,
                   parity=parity, stopbits=1)
    hub.update(timeout=3, message_wait_milliseconds=100, sensors=sensors)
    package: dict = {"modbus": [hub]}
    if binary:
        package["template"] = [{"binary_sensor": binary}]
    return package


def render(package: dict) -> str:
    return HEADER + yaml.safe_dump(package, allow_unicode=True, sort_keys=False, width=1000)
