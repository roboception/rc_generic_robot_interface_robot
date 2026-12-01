# FANUC Generic Robot Interface for Roboception Vision Systems

This document describes the FANUC client implementation for Roboception's Generic Robot Interface (GRI). The GRI enables FANUC robots to communicate with Roboception 3D vision systems through a simple, streamlined interface.

## Overview

The FANUC GRI client provides a straightforward way to integrate Roboception vision capabilities into your FANUC robot programs. Instead of complex register manipulation, you can access vision functions through simple CALL statements and status checks.

**This integration uses the GRI protocol version defined by Roboception firmware 25.10 and later**

### Key Features

- **Vision Job Execution**: Trigger synchronous and asynchronous vision jobs
- **Pose Retrieval**: Get object poses directly into robot position registers
- **Related Poses**: Retrieve associated poses for the current primary object
- **Hand-Eye Calibration**: Perform camera-robot calibration procedures
- **Error Handling**: Consistent status reporting across all functions
- **Background Processing**: Non-blocking operation for complex workflows

### Interface Design

The interface uses familiar FANUC programming patterns:

```fanuc
! Trigger a vision job
CALL GRI_TRIGGER_JOB_SYNC(1) ;

! Check result status
IF R[150:gri error code]=0,JMP LBL[1] ;
```

All communication complexity is handled internally, exposing only the essential functions needed for robot programming.

## Installation

### Required Controller Options

| Option | Code | Why |
|---|---|---|
| User Socket Messaging | R648 | TCP/IP client socket to the GRI server. Without it the client tags `C1:`..`C8:` under `HOST COMM` cannot be set up for sockets. |
| KAREL | R632 | Runs the background module `gri_comm_background.pc`. Often already included on R-30iB / R-30iB Plus. |

Check on the teach pendant: `MENU` → `STATUS` → `Version ID`, then the `SOFTWARE` page; both options must be listed. In ROBOGUIDE, add them to an existing workcell via right-click on the robot → `Properties` → `Serialize Robot` → `Create as a modification of the existing robot` → `Next` to the `Robot Options` page.

### Required Files

Load the following files onto your FANUC robot controller:

**Compiled background module** (load .pc file):
- `gri_comm_background.pc` - Background communication handler (contains all protocol logic and routines)

**TP Programs** (load .ls files):
- `GRI_OPEN_COMMUNICATION.LS` - System initialization
- `GRI_SETFRAMES.LS` - Utility to standardize frames (sets `UF:0` world and `UT:0` flange)
- `GRI_TRIGGER_JOB_SYNC.LS` - Execute vision job (blocking)
- `GRI_TRIGGER_JOB_ASYNC.LS` - Execute vision job (non-blocking)
- `GRI_GET_JOB_STATUS.LS` - Check async job status
- `GRI_GET_NEXT_GRASP.LS` - Retrieve additional poses
- `GRI_GET_RELATED_GRASP.LS` - Retrieve related poses
- `GRI_HEC_INIT.LS` - Initialize hand-eye calibration
- `GRI_HEC_SET_POSE.LS` - Set calibration pose
- `GRI_HEC_CALIBRATE.LS` - Execute calibration
- `GRI_QUIT.LS` - System shutdown and log file generation

Optional example programs (load .ls files):
- `GRI_EXAMPLE_PICK_AND_PLACE.LS` - Example pick-and-place application
- `GRI_EXAMPLE_HEC.LS` - Example hand–eye calibration flow

### Build from Source (recommended)

- It is recommended to compile the background module from source on your own setup for maximum compatibility.
- Only the background KAREL program `gri_comm_background.kl` needs to be compiled. It `%INCLUDE`s `gri_common_const.kl` (protocol, constants, register mapping) during compilation, so you do not compile that separately. `gri_web_run.kl` is an optional test helper for the scripted deploy.
- Steps (requires FANUC KAREL tools):
  1. Open a shell in `FANUC/karel/`.
  2. Run `setrobot` to generate/update `robot.ini` for your controller.
  3. Run `ktrans gri_comm_background.kl` to produce `gri_comm_background.pc`.
  4. Load the generated `gri_comm_background.pc` and the TP programs (`.ls`) onto the controller.

- Precompiled binary: A precompiled `gri_comm_background.pc` (built for V9.40, `SERVER_IP` empty, so `C3:` is set up via Host Comm) is included in this repository. It may work, but due to controller software/version differences, compiling locally is recommended to avoid compatibility issues.

### Scripted Deploy (ROBOGUIDE or controller)

`FANUC/tools/deploy_roboguide.py` builds, uploads and configures everything in one go, with no clicking on the pendant. It needs Python 3 and FANUC WinOLPC (ships with ROBOGUIDE, provides `ktrans`/`maketp`).

```
python FANUC/tools/deploy_roboguide.py --server-ip 192.168.1.20
python FANUC/tools/deploy_roboguide.py --robot 192.168.1.10 --server-ip 192.168.1.20 --version V9.30-1
python FANUC/tools/deploy_roboguide.py --steps test --test-program GRI_EXAMPLE_ASYNC
```

- `build`: compiles the KAREL programs and all `TP/*.LS` with `maketp`; with `--server-ip`, the IP is baked in (`SERVER_IP` in `gri_common_const.kl`), without it `C3:` is set up via Host Comm as below
- `upload`: copies the `.pc`/`.tp` files by FTP to `MD:`
- `configure`: sets `$KAREL_ENB = 1` through the controller's web server
- `status`: shows `$KAREL_ENB`, client `C3:` and `R[149]`/`R[150]`
- `test` (only when asked for, needs `--test-program`): starts a TP program (`GRI_*` or `AAA_GRI_*`) through the `GRI_WEB_RUN` helper and prints the registers and the KAREL log

With `SERVER_IP` set, the background program configures client `C3:` itself (protocol `SM`, server IP, startup state `START`), so the Host Comm setup below is not needed. The startup state only takes effect after the first cold start (ROBOGUIDE: Robot → Restart Controller → Cycle Power); until then the connection attempt hangs.

### Robot Controller Configuration

1. **Enable KAREL Processing**
   - Navigate to: MENU → NEXT → SYSTEM → Variables
   - Set `$KAREL_ENB = 1`

2. **Network Configuration**
   - Ensure robot controller can reach the vision system
   - Default connection: IP of vision system, Port 7100
   - Configure client tag `C3:` (requires R648): MENU → SETUP → Host Comm → F4 SHOW → Clients → `C3:`
     - Protocol: `SM`
     - Server IP/Hostname: IP of your GRI server (e.g. `1.2.3.4`)
     - Startup State: `START`, then F2 DEFINE and F3 START
   - Note: the background task sets `$HOSTC_CFG[3].$SERVER_PORT` to `7100` automatically (socket `C3:`)
   - Alternative: set `SERVER_IP` in `gri_common_const.kl` before compiling (the deploy script does this with `--server-ip`); the background task then sets up `C3:` itself, see Scripted Deploy

3. **Example Programs**
   - `GRI_EXAMPLE_PICK_AND_PLACE.LS`: Open and run to see a complete cycle. It starts communication, triggers a sync job, checks `R[150]`, uses `PR[53]` as the grasp pose, computes a simple pre‑grasp (`PR[54]` = `PR[53]` with Z offset), moves, and shuts down communication.
   - `GRI_EXAMPLE_HEC.LS`: Open and teach P[1]…P[8] with TOUCHUP, then run. It opens communication, calls `GRI_HEC_INIT(0)`, steps through `GRI_HEC_SET_POSE(0,slot)` with slots 1..8 for the 8 taught poses (automatically captures current robot position), and calls `GRI_HEC_CALIBRATE(0)`.

## Usage

### Register Usage

**IMPORTANT**: The GRI system requires the following integer registers to be kept free and undisturbed for proper operation. If these registers are already in use by your application, contact Roboception for a custom version using different registers.

**Reserved Registers (R[140-164]):**

**Configuration / Debug Registers:**
- `R[140]` `debug`: optional log detail flag (0=normal summaries, 1=enable detailed DEBUG)

**Command Registers (TP → KAREL):**
- `R[141]` `gri command`: TP→KAREL command (-1 idle)
- `R[142]` `gri param 0`: job/pipeline id
- `R[143]` `gri param 1`: slot id (HEC_SET_POSE)
- `R[144]` `gri param 2`: reserved
- `R[161]..R[164]` `gri send data_1..4`: dynamic arguments for the next `GRI_TRIGGER_JOB_SYNC` / `GRI_TRIGGER_JOB_ASYNC`, reset to 0 after each trigger (see Dynamic Arguments)

**Status Registers (KAREL → TP) - Uniform mapping:**
- `R[149]` `gri comm status`: handshake; 0 ready, -1 stopped. The background program keeps it at 0 while it runs, so `GRI_OPEN_COMMUNICATION` only starts it when it is not running yet
- `R[150]` `gri error code`: signed GRI status (<0 error, 0 ok, >0 warning)
- `R[151]` `module return`: `data_1` (module/vendor code; can be <0/0/>0)
- `R[152]` `remaining primary`: `data_2`
- `R[153]` `remaining related`: `data_3`
- `R[154]..R[159]` = `data_4..data_9`
- `R[160]` = `data_10`

- Position registers
  - `PR[53]` `gri pose`: returned pose for job/next/related

- Notes on `R[150]/R[151]`
  - Pose-returning calls (`GRI_TRIGGER_JOB_SYNC`, `GRI_GET_NEXT_GRASP`, `GRI_GET_RELATED_GRASP`):
    - On success: `R[150] = 0`; pose in `PR[53]`; counts in `R[152]/R[153]`
    - `R[150] = 5` (MISSING_ADDITIONAL_DATA): pose in `PR[53]` is valid, one additional return field was missing and reads 0
    - No poses: `R[150] = 1` (NO_POSES_FOUND)
    - Errors: `R[150] < 0` (e.g., `-4` API_RESPONSE_ERROR; raw in `R[151]`); `PR[53]` keeps its old value
  - Confirmation calls (`GRI_TRIGGER_JOB_ASYNC`, `GRI_HEC_*`): `R[150] = 0` on success; on failure `R[150] < 0` with module/vendor detail in `R[151]`
  - Status call (`GRI_GET_JOB_STATUS`): `R[150] = 0` on success; `R[152] = 1|2|3|4` → INACTIVE|RUNNING|DONE|FAILED. A failed async job answers with its error code in `R[150]` and `R[152] = 4` (FAILED)
  - `R[151]..R[160]` always hold the data of the last server response, also on errors
  - `R[150] = -100` (client side, never sent by the server): no valid response (socket error, invalid header) or the background program is not running. `R[151]..R[160]` are 0. After a communication error the background program stops (`R[149] = -1`); call `GRI_OPEN_COMMUNICATION` to reconnect



### Frame Convention

- KAREL always exchanges poses on the wire as world/base → flange (mm/deg).
- All LS examples standardize frames at program start by calling:
  - `CALL GRI_SETFRAMES` (sets `UF:0` world and `UT:0` flange)
- Tool 0 must be the identity (flange). If Tool 0 was modified, correct it or transform poses accordingly.

Changing the convention (advanced):
- If you must use a different UF/UT, update `FANUC/TP/GRI_SETFRAMES.LS` accordingly, or manage frames yourself and remove the helper call from your program.
- Alternatively, keep world→flange in `PR[53]` and transform it to your chosen UF before moving.

### Simple Vision-Guided Picking

```fanuc
/PROG VISION_PICK_EXAMPLE
/MN
  ! Standardize frames: UF:0 (world), UT:0 (flange)
  CALL GRI_SETFRAMES ;
  ! Start GRI communication
  CALL GRI_OPEN_COMMUNICATION ;
  
  ! Execute vision job
  CALL GRI_TRIGGER_JOB_SYNC(1) ;
  
  ! Check if object was detected
  IF R[150:gri error code]=0,JMP LBL[1] ;
  MESSAGE[No parts detected] ;
  JMP LBL[2] ;
  
  LBL[1:pick_object] ;
  ! Move to detected pose (in PR[53]) using world/base and flange
  UFRAME_NUM=0 ;
  UTOOL_NUM=0 ;
  L PR[53:gri pose] 200mm/sec FINE ;
  ! Execute gripper close
  DO[1:Gripper]=ON ;
  
  LBL[2:cleanup] ;
  CALL GRI_QUIT ;
/END
```

### Multiple Object Processing

```fanuc
/PROG PROCESS_MULTIPLE_OBJECTS
/MN
  
  ! Process objects until none remain
  LBL[1:next_object] ;
  CALL GRI_GET_NEXT_GRASP(1) ;
  
  ! Exit if no more objects
  IF R[150:gri error code]<>0,JMP LBL[2] ;
  
  ! Process detected object
  J P[1:approach] 100% FINE ;
  L PR[53:gri pose] 100mm/sec FINE ;
  DO[1:Gripper]=ON ;
  L P[1:approach] 100mm/sec FINE ;
  J P[2:dropoff] 100% FINE ;
  DO[1:Gripper]=OFF ;
  
  ! Continue to next object
  JMP LBL[1] ;
  
  LBL[2:finished] ;
  MESSAGE[Processing complete] ;
  CALL GRI_QUIT ;
/END
```

### Asynchronous Processing

```fanuc
! Start background job
CALL GRI_TRIGGER_JOB_ASYNC(1) ;
IF R[150:gri error code]<>0, JMP LBL[1] ;

! Continue with other tasks
CALL OTHER_ROBOT_OPERATIONS ;

! Poll job status until done
LBL[2:poll] ;
CALL GRI_GET_JOB_STATUS(1) ;
IF R[152:data 2]=2, JMP LBL[2] ;      -- RUNNING
IF R[152:data 2]<>3, JMP LBL[1] ; -- not DONE

! Job is DONE → fetch results
LBL[3:next] ;
CALL GRI_GET_NEXT_GRASP(1) ;
IF R[150:gri error code]<>0, JMP LBL[4] ;
UFRAME_NUM=0 ;
UTOOL_NUM=0 ;
L PR[53:gri pose] 150mm/sec FINE ;
IF R[152:remaining primary]>0, JMP LBL[3] ;
LBL[4:finished] ;
JMP LBL[5] ;

LBL[1:async_failed] ;
MESSAGE[Async job failed - see R151] ;
LBL[5:after] ;
```

### Dynamic Arguments and Additional Return

Requires rc_cube firmware 26.07 or newer.

A GRI job can take values from the robot (`dynamic_args`) and return extra values next to the pose (`additional_return`).

- **Dynamic arguments:** write `data_1..data_4` to `R[161]..R[164]` right before `GRI_TRIGGER_JOB_SYNC` or `GRI_TRIGGER_JOB_ASYNC`. They are inserted into the job's service arguments as configured in `dynamic_args`. The background task reads them once per trigger and resets them to 0, so set them before every trigger that needs them.
  - Integer register (`R[163]=2`): sent as it is. Use this for map keys and ints.
  - Real register (`R[161]=0.03`): sent as float scaled by 1e6 (30000). Note that TP arithmetic such as `R[163]=4/2` gives a real.
- **Additional return:** `R[154]..R[160]` (`data_4..data_10`) hold the job's `additional_return` values as configured by `target_field`. Floats are scaled by 1e6 (`R[154]=238542` is 0.238542), maps are plain integers from the job's `maps`.
- New error codes: `-19` TYPE_CONVERSION_ERROR, `-20` UNMAPPED_VALUE_ERROR, `+5` MISSING_ADDITIONAL_DATA (warning, pose valid; the missing field reads 0, so do not use 0 as a key in a job's `maps`).
- `-19/-20` on a primary pose (`GRI_TRIGGER_JOB_SYNC`, `GRI_GET_NEXT_GRASP`): the server has already taken that pose from the queue; the next call returns the next pose.
- Async jobs: a bad dynamic argument is only found when the job runs, so the trigger itself succeeds. The error arrives via `GRI_GET_JOB_STATUS` (`R[152] = 4` FAILED, error code in `R[150]`).

Example with job 2 from the ABB README (ItemPick, `data_1`/`data_2` suction surface in m, `data_3` frame via the `frames` map, 1 = camera, 2 = external):

```fanuc
  R[161:gri send data_1]=0.03 ;
  R[162:gri send data_2]=0.03 ;
  R[163:gri send data_3]=2 ;
  CALL GRI_TRIGGER_JOB_SYNC(2) ;
  IF R[150:gri error code]=0,JMP LBL[1] ;
  IF R[150:gri error code]=5,JMP LBL[1] ;
  JMP LBL[2] ;
  LBL[1:pick] ;
  !PR[53] valid, quality in R[154] ;
  LBL[2:done] ;
```

Without `data_3` this job answers `-20` (0 is not in `frames`). Tested end to end on ROBOGUIDE V9.40 against an rc_cube: sync trigger with and without arguments, and async trigger followed by next pose.

## Status Codes

`R[150]` semantics are uniform across functions:

- `R[150] = 0`: success
- `R[150] < 0`: error (see `R[151]` for module/vendor detail)
- `R[150] > 0`: warning/non-fatal (e.g., `1` = NO_POSES_FOUND). Only `5` (MISSING_ADDITIONAL_DATA) comes with a valid pose in `PR[53]`
- `R[150] = -100`: communication error or background program not running (client side, see Register Usage)

For job status (`GRI_GET_JOB_STATUS`): `R[150] = 0` on success and `R[152] ∈ {1,2,3,4}` → INACTIVE|RUNNING|DONE|FAILED.

## Hand-Eye Calibration

Perform camera-robot calibration using the built-in calibration functions.

Quick start using the example program:
- Open `GRI_EXAMPLE_HEC.LS` on the teach pendant
- Teach P[1]–P[8] using TOUCHUP at the desired calibration views
- Run the program; it will initialize HEC, record each taught pose, and execute calibration

```fanuc
! Initialize calibration
CALL GRI_OPEN_COMMUNICATION ;
CALL GRI_HEC_INIT(0) ;
IF R[150:gri error code]<>0,JMP LBL[1] ;

! Capture calibration poses
J P[10:cal_pos_1] 100% FINE ;
CALL GRI_HEC_SET_POSE(0,1) ;

J P[11:cal_pos_2] 100% FINE ;
CALL GRI_HEC_SET_POSE(0,2) ;

...

J P[17:cal_pos_8] 100% FINE ;
CALL GRI_HEC_SET_POSE(0,8) ;

! Execute calibration
CALL GRI_HEC_CALIBRATE(0) ;
IF R[150:gri error code]=0,MESSAGE[Calibration complete] ;

CALL GRI_QUIT ;
```

## Function Reference

### Vision Functions

| Function | Description |
|----------|-------------|
| `GRI_TRIGGER_JOB_SYNC(job_id)` | Execute vision job, wait for completion |
| `GRI_TRIGGER_JOB_ASYNC(job_id)` | Start vision job, return immediately |
| `GRI_GET_JOB_STATUS(job_id)` | Check status of asynchronous job |
| `GRI_GET_NEXT_GRASP(job_id)` | Retrieve next pose from job results |
| `GRI_GET_RELATED_GRASP(job_id)` | Retrieve related pose(s) for current primary result |

### Calibration Functions

| Function | Description |
|----------|-------------|
| `GRI_HEC_INIT(pipeline)` | Initialize hand-eye calibration |
| `GRI_HEC_SET_POSE(pipeline,slot)` | Record calibration pose in slot 1..8 (automatically captures current robot position) |
| `GRI_HEC_CALIBRATE(pipeline)` | Execute calibration calculation |

### System Control

| Function | Description |
|----------|-------------|
| `GRI_OPEN_COMMUNICATION` | Initialize vision system connection |
| `GRI_QUIT` | Shutdown vision system connection |

## Troubleshooting

### Communication Issues

**Problem**: `GRI_OPEN_COMMUNICATION` fails to start
- Verify `KAREL_ENB = 1` in system variables
- Check network connectivity to vision system
- Ensure socket C3 is properly configured

### Collecting Logs for Support
- Log file: `UD1:gri_comm_background.txt` (front USB port = UD1)
- Important: The log is finalized when the background program stops. If an issue occurs, run `GRI_QUIT.LS` to stop the background program, then collect the log.
- How to copy from UD1:
  - Use a USB stick formatted FAT/FAT32 (≤32GB recommended), single primary partition
  - Insert into the controller’s front USB port
  - On the pendant: MENU → FILE → UTIL → Set Device → select `UD1:`
  - Navigate to `UD1:` and copy `gri_comm_background.txt`
  - Safely remove the USB stick and attach the log to your support request

### No Objects Detected

- If the pose-returning call does not find a pose, `R[150]` will be `1` (NO_POSES_FOUND). Check scene and job configuration.
- Check scene lighting and part visibility
- Verify vision job configuration on vision system
- Confirm camera positioning and focus


## System Architecture

The FANUC GRI client uses a layered architecture:

- **TP Programs**: Simple interface functions callable from user programs
- **Background Module**: Compiled KAREL `.pc` (`gri_comm_background.pc`) handling socket/protocol and register bridging
- **TCP Socket**: Binary protocol communication with vision system

## Deployment Checklist

- [ ] `gri_comm_background.pc` loaded
- [ ] All TP programs (.ls files) loaded
- [ ] KAREL_ENB = 1 configured
- [ ] Network connectivity verified
- [ ] System executes without errors
- [ ] Hand-eye calibration completed (if required)
- [ ] Production program integration completed

## Integration Notes

### Existing Program Integration

The GRI client integrates with existing FANUC programs by adding vision calls at appropriate points:

```fanuc
! Your existing program structure
CALL INITIALIZE_SYSTEM ;
CALL SETUP_GRIPPER ;

! Add vision capability
CALL GRI_OPEN_COMMUNICATION ;
CALL GRI_TRIGGER_JOB_SYNC(1) ;
IF R[150:gri error code]=0,CALL PROCESS_VISION_RESULT ;
CALL GRI_QUIT ;

! Continue with existing logic
CALL CLEANUP_SYSTEM ;
```

### Error Handling Integration

Integrate GRI error handling with your existing error management:

```fanuc
CALL GRI_TRIGGER_JOB_SYNC(1) ;
IF R[150:gri error code]=0, CALL PROCESS_OBJECT ;
IF R[150:gri error code]<0, CALL HANDLE_VISION_ERROR ;
IF R[150:gri error code]>0, CALL HANDLE_NO_POSE_OR_WARNING ;
```

Note: A "no object" situation is signaled as `R[150]=1` (NO_POSES_FOUND). Consider branching on `R[151]` for module/vendor specific details when needed.

The system provides consistent, reliable communication with Roboception vision systems while maintaining the familiar FANUC programming environment.

## Protocol Notes (Fixed by Server)

- Protocol: Version 1 (V1)
- Header: 8 bytes (ASCII "GRI\0", version, length, pose_format, action)
- Lengths: request 54 bytes, response 80 bytes
- Job ID: uint16 (LE); Error code: int16 with sign semantics
- Pose format: EULER_ZYX_B_DEG (26) fixed for FANUC
  - rot_1 = W (about X''), rot_2 = P (about Y'), rot_3 = R (about Z), in requests and responses
  - Mapped to XYZWPR in `PR[53]` as W, P, R
- Scaling: All pose components are int32 scaled by 1e6
- Job status: returned in `data_2` (mapped to `R[152]`)

See `karel/gri_common_const.kl` for the exact packing/unpacking.
