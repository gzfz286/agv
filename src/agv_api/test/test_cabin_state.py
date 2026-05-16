import pytest

from agv_api.cabin_state import CabinStateStore
from agv_api.models import ApiError


def test_status_returns_7_real_cabins_and_disabled_virtual_8():
    store = CabinStateStore()
    cabins = store.to_api_list()
    assert len(cabins) == 8
    assert [c["loc"] for c in cabins] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert cabins[0]["status"] == "EMPTY"
    assert cabins[7] == {
        "loc": 8,
        "status": "EMPTY",
        "rfid": "",
        "code": "",
        "disabled": True,
        "fullSensor": False,
    }


def test_target_cabin_8_is_rejected_as_disabled():
    store = CabinStateStore()
    with pytest.raises(ApiError) as err:
        store.require_pick_target(8)
    assert err.value.status == 400
    assert err.value.code == "CABIN_DISABLED"


def test_pick_and_unload_update_business_binding():
    store = CabinStateStore()
    loc = store.require_pick_target(1)
    store.mark_picked(loc, rfid="RFID-1", code="SAMPLE-1")
    assert store.to_api_list()[0]["status"] == "FULL"
    assert store.find_unload_source(source_cabin=None, rfid="RFID-1") == 1
    record = store.mark_unloaded(1)
    assert record == {"cabinLoc": 1, "rfid": "RFID-1", "code": "SAMPLE-1"}
    assert store.to_api_list()[0]["status"] == "EMPTY"


def test_reset_cargo_state_clears_real_cabins_but_keeps_disabled_8():
    store = CabinStateStore()
    store.mark_picked(2, rfid="RFID-2", code="SAMPLE-2")
    payload = store.reset_cargo_state(operator="zhangsan", reason="manual clear", now="2026-04-11T10:45:00Z")
    assert payload["cargoState"]["loaded"] is False
    assert payload["cargoState"]["loadedCount"] == 0
    assert payload["cargoState"]["lastResetBy"] == "zhangsan"
    assert payload["cabins"][1]["status"] == "EMPTY"
    assert payload["cabins"][7]["disabled"] is True


def test_cabin_state_methods_accept_positional_business_arguments():
    store = CabinStateStore()
    store.mark_picked(3, "RFID-3", "SAMPLE-3")
    assert store.to_api_list()[2]["status"] == "FULL"
    assert store.find_unload_source(None, "RFID-3") == 3

    payload = store.reset_cargo_state("lisi", "clear", "2026-04-11T10:46:00Z")

    assert payload["cargoState"]["loaded"] is False
    assert payload["cargoState"]["loadedCount"] == 0
    assert payload["cargoState"]["lastResetAt"] == "2026-04-11T10:46:00Z"
    assert payload["cargoState"]["lastResetBy"] == "lisi"
    assert payload["cabins"][2]["status"] == "EMPTY"


def test_find_unload_source_rejects_missing_or_empty_rfid_when_no_source_cabin():
    store = CabinStateStore()
    for rfid in (None, ""):
        with pytest.raises(ApiError) as err:
            store.find_unload_source(None, rfid)
        assert err.value.status == 400
        assert err.value.code == "INVALID_PARAM"
        assert err.value.message == "rfid is required when sourceCabin is not provided"


def test_find_unload_source_matches_only_full_cabins_by_rfid():
    store = CabinStateStore()
    store.mark_picked(5, "RFID-5", "SAMPLE-5")
    assert store.find_unload_source(None, "RFID-5") == 5

    store.mark_unloaded(5)

    with pytest.raises(ApiError) as err:
        store.find_unload_source(None, "RFID-5")
    assert err.value.status == 400
    assert err.value.code == "NO_SAMPLE"


def test_find_unload_source_rejects_rfid_mismatch_for_explicit_source_cabin():
    store = CabinStateStore()
    store.mark_picked(4, "RFID-4", "SAMPLE-4")

    with pytest.raises(ApiError) as err:
        store.find_unload_source(4, "OTHER")
    assert err.value.status == 400
    assert err.value.code == "RFID_MISMATCH"
