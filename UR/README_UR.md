# Generic Robot Interface (GRI) - URScript client for Universal Robots

A URScript client for the GRI of rc_cube and rc_visard devices. It uses only standard
URScript socket functions, so it needs no URCap and no extra options.

- Runs on all three controller generations, tested on URSim against an rc_cube with firmware 26.10:
  CB3 (PolyScope 3.15.8), e-Series (PolyScope 5.26.3) and PolyScope X (10.15), UR5/UR5e.
  Also run on a real UR Gen7 (PolyScope X 10.15) with an rc_visard; CB3 and e-Series are tested on URSim only.
- All GRI actions: status, sync/async jobs, next and related poses, hand-eye calibration
- Dynamic arguments (request `data_1`..`data_4`) and additional return values
  (response `data_4`..`data_10`, firmware 26.07 and newer)
- Pose format `AXIS_ANGLE_RAD` (3): poses are UR poses `p[x, y, z, rx, ry, rz]` in m and rad

## Files

| File | Content |
|---|---|
| `gri_client.script` | The client: constants, protocol and the `gri_*` functions. Load it first. |
| `gri_example_main.script` | Example program: status, sync and async job, poses, dynamic arguments and additional return |
| `gri_example_hec.script` | Hand-eye calibration over eight taught poses |
| `tests/gri_edge_cases.script` | Edge-case tests against a live rc_cube (same cases as ABB and FANUC) |

## Setup

1. Configure the jobs on the rc_cube (Web GUI: Generic Robot Interface). The client sends
   pose format `AXIS_ANGLE_RAD` with every request; nothing to set for it.
2. Copy `gri_client.script` (and an example) to the robot.
3. In the program, load `gri_client.script` before any call: PolyScope 5 Script node
   with "File", PolyScope X Script node, or paste it into the installation's script.
4. Call `gri_connect("<sensor ip>")` once, then the functions below.

## Functions

All request functions return `True` on success and leave the response in globals:

| Global | Content |
|---|---|
| `gri_last_error` | Error code: 0 ok, < 0 error, > 0 warning, -100 no connection. Text: `gri_error_text(code)` |
| `gri_last_pose` | Returned pose, `p[...]` in m and rad |
| `gri_last_data` | `data_1`..`data_10` as list index 0..9 (raw int32) |

`gri_last_data[0]` is the node return code, `[1]` the remaining primary poses,
`[2]` the remaining related poses, `[3]`..`[9]` the additional return values `data_4`..`data_10`.

| Function | Action |
|---|---|
| `gri_connect(ip, port=7100)`, `gri_disconnect()` | Open / close the connection |
| `gri_get_status()` | `True` if the server is ready |
| `gri_trigger_job_sync(job_id, d1=0, d2=0, d3=0, d4=0)` | Run the job, first pose in `gri_last_pose` |
| `gri_trigger_job_async(job_id, d1=0, d2=0, d3=0, d4=0)` | Start the job and return |
| `gri_get_job_status(job_id)` | `GRI_JOB_STATUS_*` (2 running, 3 done, 4 failed) |
| `gri_wait_for_job(job_id, timeout_s=10.0, poll_s=0.5)` | `True` once the job is done |
| `gri_get_next_pose(job_id)`, `gri_get_related_pose(job_id)` | Next primary / related pose |
| `gri_hec_init(pipeline_id)`, `gri_hec_set_pose(pipeline_id, slot)`, `gri_hec_calibrate(pipeline_id)` | Hand-eye calibration, slots 1..8 |

The trigger functions and `gri_hec_set_pose` send the current flange pose
(`get_actual_tool_flange_pose()`) along. A communication failure sets `gri_last_error` to -100
and closes the socket; call `gri_connect` again.

```python
gri_connect("192.168.0.10")
if gri_trigger_job_sync(0):
  movel(gri_last_pose, a=0.5, v=0.1)
else:
  popup("GRI: " + gri_error_text(gri_last_error))
end
```

## Dynamic arguments and additional return

A job with `dynamic_args` takes its arguments from `data_1`..`data_4` of the trigger. Float
arguments are sent as value × 1e6 (`gri_float`), int and map arguments as they are.
Additional return values arrive in `gri_last_data[3]`..`[9]`; float fields are value × 1e6
(`gri_to_float`).

```python
# job 2: data_1/data_2 suction surface in m (float), data_3 pose frame (map 1 camera, 2 external)
if gri_trigger_job_sync(2, gri_float(0.03), gri_float(0.03), 2):
  quality = gri_to_float(gri_last_data[3])   # data_4, float
  grasp_type = gri_last_data[4]              # data_5, map value
end
```

An unmapped or invalid argument fails the job with -20 / -19 (`gri_last_error`).

## Names

The client uses only names starting with `gri_` or `GRI_`, for functions, globals and its own
working variables. Your program may use any other names, also globals like `i` or `data`: URScript
writes a plain assignment inside a function to a global of the same name, which is why the client
keeps its working variables prefixed.

## PolyScope X: example programs (PolyScope X 10.15)

`polyscopex/` has two ready programs that call GRI instead of the Roboception URCap service node.
Their GRI actions are script nodes of one or two lines, the client is in a script node "GRI client"
(`gri_client.script` plus `polyscopex/gri_polyscopex_helpers.script`).

- `GRI_Example_Main.program.json`: sync job, move to the pose, next and related pose, async job.
- `GRI_Example_HEC.program.json`: hand-eye calibration with eight Move nodes `HEC_1` .. `HEC_8`.

To use one: copy the file to the controller (`/ur/bin/backend/applications/<id>/<id>.program.json`,
set `dateSaved` / `dateModified` in it to the controller clock, otherwise the pendant may keep an
older version) and open it. Then adapt the node **GRI settings** at the top: sensor IP and job numbers
(`GRI_IP`, `GRI_JOB_SYNC`, `GRI_JOB_ASYNC`, for HEC `GRI_HEC_PIPELINE`). Replace the placeholder
script nodes `gripper_close`, `gripper_open`, `gripper_activate` with your gripper, and in the HEC
program teach the eight `HEC_` poses (they hold placeholder values).

Helpers from `gri_polyscopex_helpers.script`: `gri_open(ip)` connects and checks the sensor,
`gri_require(ok, what)` stops the program with a popup if a call failed, `gri_grasp()` returns the
returned pose as a waypoint, `gri_above(wp, dz)` the same pose dz metres higher, `gri_tool_down(wp)`
the pose with the tool pointing straight down (a grasp can be tilted by 30 deg or more; the main
program has this as a commented line). They use the waypoint struct (`p`, `frame`, `q`) that exists
only on PolyScope X, which is why they are a separate file.

PolyScope X declares variables only through certain nodes, a script node cannot. The programs
declare `rc_pose` and `rc_prepose` with an **Assignment** node of variable type waypoint, value mode
expression `struct(p = p[0, 0, 0, 0, 0, 0], frame = "base", q = [0, 0, 0, 0, 0, 0])`, before the
vision call; the Move nodes after it stay normal Move nodes. A pose-typed assignment or the value 0
did not work for the pendant.

## Debugging

- `gri_log(text)` writes to the PolyScope log; the examples report through it.
- A run that stops without output: check the PolyScope log for a runtime error.
