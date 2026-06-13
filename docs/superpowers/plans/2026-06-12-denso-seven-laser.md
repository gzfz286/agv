# Denso Seven Laser Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Configure the lower computer for seven HL-LAS1 laser sensors on UART5 at 9600 baud, and expose all seven laser addresses/thresholds/readings in the upper-computer hardware configuration UI.

**Architecture:** Keep the existing lower-computer seven-laser model: index 0 is platform, indexes 1-6 are cabins. The production Denso sequence already reads laser stable-present/stable-empty conditions; implementation focuses on serial settings, configuration round-trip, and upper UI controls. Existing speed-limit/logging edits in the working tree must be preserved.

**Tech Stack:** AMKN8638 C firmware, Qt/C++ UI source, Python source-level pytest tests.

---

### Task 1: Lower UART5 Baud Guard

**Files:**
- Modify: `E:\项目\电装项目\下位机\targets\AMKN8638\config\AMKN8638_Config.h`
- Modify: `src/agv_mcu_bridge/test/test_lower_denso_modbus_source.py`

- [ ] **Step 1: Write the failing test**

Add a source test that reads `AMKN8638_Config.h` and asserts `#define UART5_BAUD        9600` is present.

- [ ] **Step 2: Run the failing test**

Run:

```powershell
python -m pytest src/agv_mcu_bridge/test/test_lower_denso_modbus_source.py -q
```

Expected: fail because UART5 is still configured as 115200.

- [ ] **Step 3: Implement the baud change**

Change only `UART5_BAUD` from `115200` to `9600`; leave UART5 word length, stop bits, and parity unchanged as 8N1.

- [ ] **Step 4: Re-run the test**

Run:

```powershell
python -m pytest src/agv_mcu_bridge/test/test_lower_denso_modbus_source.py -q
```

Expected: pass or reveal unrelated existing test drift that must be reported.

### Task 2: Upper UI Seven-Laser Configuration

**Files:**
- Modify: `src/agv_ui/include/agv_ui/pages/HardwareConfigPage.h`
- Modify: `src/agv_ui/src/pages/HardwareConfigPage.cpp`
- Modify: `src/agv_ui/test/test_denso_cabin_ui_source.py`

- [ ] **Step 1: Write failing UI source tests**

Update tests so the hardware config page must save full arrays:

```python
assert 'chunk["laser_addr"]' in save_body
assert 'chunk["laser_present_mm"]' in save_body
assert 'chunk["laser_clear_mm"]' in save_body
```

Add assertions that seven labels or controls exist for platform plus six cabin lasers, and keep the existing `kMd2865SpeedMax = 240000` expectation.

- [ ] **Step 2: Run the failing UI tests**

Run:

```powershell
python -m pytest src/agv_ui/test/test_denso_cabin_ui_source.py -q
```

Expected: fail because the current UI saves legacy `tof_*` single-value fields and displays only one laser readout.

- [ ] **Step 3: Implement the UI controls**

Extend `DensoWidgets` with seven address spin boxes and seven present/clear threshold spin boxes. Build compact rows named platform, cabin 1, cabin 2, cabin 3, cabin 4, cabin 5, and cabin 6. Keep legacy `tof_*` fields only where needed for backward compatibility while new saves send full arrays.

- [ ] **Step 4: Implement save/load/read-all behavior**

Save `laser_addr`, `laser_present_mm`, and `laser_clear_mm` arrays. Load those arrays from config status, falling back to legacy `tof_*` values only when arrays are missing. Change the read button to use `sensor/read_all` or `sensor/laser_read_all`, then display all seven values when a `laser_all` event or Denso status event arrives.

- [ ] **Step 5: Re-run UI tests**

Run:

```powershell
python -m pytest src/agv_ui/test/test_denso_cabin_ui_source.py -q
```

Expected: pass or reveal unrelated existing test drift that must be reported.

### Task 3: Targeted Regression Check

**Files:**
- Test only.

- [ ] **Step 1: Run combined targeted tests**

Run:

```powershell
python -m pytest src/agv_mcu_bridge/test/test_lower_denso_modbus_source.py src/agv_ui/test/test_denso_cabin_ui_source.py -q
```

Expected: both targeted suites pass.

- [ ] **Step 2: Review diffs**

Run:

```powershell
git diff -- src/agv_ui/include/agv_ui/pages/HardwareConfigPage.h src/agv_ui/src/pages/HardwareConfigPage.cpp src/agv_ui/test/test_denso_cabin_ui_source.py src/agv_mcu_bridge/test/test_lower_denso_modbus_source.py docs/superpowers/plans/2026-06-12-denso-seven-laser.md docs/superpowers/specs/2026-06-11-denso-seven-laser-rfid-design.md
git -C E:\项目\电装项目\下位机 diff -- source/denso_cabin.c source/denso_cabin.h source/protocol.c targets/AMKN8638/config/AMKN8638_Config.h
```

Expected: diffs preserve existing speed-limit changes and only add seven-laser implementation work.
