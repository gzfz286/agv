from __future__ import annotations

from dataclasses import dataclass

from .models import ApiError, utc_now


@dataclass
class CabinRecord:
    loc: int
    status: str = "EMPTY"
    rfid: str = ""
    code: str = ""
    disabled: bool = False
    full_sensor: bool = False

    def to_api(self) -> dict:
        return {
            "loc": self.loc,
            "status": self.status,
            "rfid": self.rfid,
            "code": self.code,
            "disabled": self.disabled,
            "fullSensor": self.full_sensor,
        }


class CabinStateStore:
    def __init__(self):
        self._cabins = {loc: CabinRecord(loc=loc) for loc in range(1, 8)}
        self._last_reset_at: str | None = None
        self._last_reset_by: str | None = None

    def to_api_list(self) -> list[dict]:
        real = [self._cabins[loc].to_api() for loc in range(1, 8)]
        real.append({
            "loc": 8,
            "status": "EMPTY",
            "rfid": "",
            "code": "",
            "disabled": True,
            "fullSensor": False,
        })
        return real

    def cargo_state(self) -> dict:
        loaded_count = sum(1 for cabin in self._cabins.values() if cabin.status == "FULL")
        return {
            "loaded": loaded_count > 0,
            "loadedCount": loaded_count,
            "lastResetAt": self._last_reset_at,
            "lastResetBy": self._last_reset_by,
        }

    def require_pick_target(self, target_cabin: int | None) -> int:
        if target_cabin is None:
            for loc, cabin in self._cabins.items():
                if not cabin.disabled and cabin.status == "EMPTY" and not cabin.full_sensor:
                    return loc
            raise ApiError(400, "CABIN_FULL", "无可用库位")
        if target_cabin == 8:
            raise ApiError(400, "CABIN_DISABLED", "库位已禁用")
        if target_cabin not in self._cabins:
            raise ApiError(400, "INVALID_PARAM", "targetCabin must be 1-7")
        cabin = self._cabins[target_cabin]
        if cabin.disabled:
            raise ApiError(400, "CABIN_DISABLED", "库位已禁用")
        if cabin.status == "FULL" or cabin.full_sensor:
            raise ApiError(400, "CABIN_FULL", "库位已满")
        return target_cabin

    def mark_picked(self, loc: int, rfid: str = "", code: str = "") -> None:
        cabin = self._cabins[loc]
        cabin.status = "FULL"
        cabin.rfid = rfid
        cabin.code = code
        cabin.full_sensor = True

    def find_unload_source(self, source_cabin: int | None, rfid: str | None) -> int:
        if source_cabin is not None:
            if source_cabin == 8:
                raise ApiError(400, "CABIN_DISABLED", "库位已禁用")
            if source_cabin not in self._cabins:
                raise ApiError(400, "INVALID_PARAM", "sourceCabin must be 1-7")
            if self._cabins[source_cabin].status != "FULL":
                raise ApiError(400, "CABIN_EMPTY", "库位为空")
            if rfid and self._cabins[source_cabin].rfid != rfid:
                raise ApiError(400, "RFID_MISMATCH", "RFID 与库位绑定不一致")
            return source_cabin
        if not rfid:
            raise ApiError(400, "INVALID_PARAM", "rfid is required when sourceCabin is not provided")
        matches = [
            loc
            for loc, cabin in self._cabins.items()
            if cabin.status == "FULL" and cabin.rfid == rfid
        ]
        if not matches:
            raise ApiError(400, "NO_SAMPLE", "未找到对应 RFID 的样品")
        if len(matches) > 1:
            raise ApiError(400, "RFID_DUPLICATE", "RFID 在多个库位中存在")
        return matches[0]

    def mark_unloaded(self, loc: int) -> dict:
        cabin = self._cabins[loc]
        if cabin.status != "FULL":
            raise ApiError(400, "CABIN_EMPTY", "库位为空")
        record = {"cabinLoc": loc, "rfid": cabin.rfid, "code": cabin.code}
        cabin.status = "EMPTY"
        cabin.rfid = ""
        cabin.code = ""
        cabin.full_sensor = False
        return record

    def reset_cargo_state(self, operator: str = "", reason: str = "", now: str | None = None) -> dict:
        for cabin in self._cabins.values():
            cabin.status = "EMPTY"
            cabin.rfid = ""
            cabin.code = ""
            cabin.full_sensor = False
        self._last_reset_at = now or utc_now()
        self._last_reset_by = operator or None
        return {
            "vehicleId": "",
            "cabins": self.to_api_list(),
            "cargoState": self.cargo_state(),
        }
