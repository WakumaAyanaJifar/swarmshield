"""AirSim helpers (Windows/Linux). Import only in experiments that need the simulator."""

import math
import time

import msgpack

# Old msgpack caps each RPC message at 1 MB; a 1280x720 PNG is ~1.5 MB. Raise the limits before
# AirSim's RPC layer creates its Unpacker.
_BIG = 2 ** 31 - 1
if not getattr(msgpack.Unpacker, "_swarmshield_patched", False):
    _Orig = msgpack.Unpacker

    class _BigUnpacker(_Orig):
        _swarmshield_patched = True

        def __init__(self, *args, **kwargs):
            for k in ("max_buffer_size", "max_bin_len", "max_str_len", "max_array_len", "max_map_len"):
                kwargs.setdefault(k, _BIG)
            super().__init__(*args, **kwargs)

    msgpack.Unpacker = _BigUnpacker

import airsim  # noqa: E402

from . import config  # noqa: E402


def connect(reset=True):
    c = airsim.MultirotorClient(ip=config.AIRSIM_IP)
    c.confirmConnection()
    if reset:
        c.reset()
        time.sleep(2)
    return c


def takeoff_all(c, drones, alt=20.0):
    for d in drones:
        c.enableApiControl(True, d)
        c.armDisarm(True, d)
    for f in [c.takeoffAsync(vehicle_name=d) for d in drones]:
        f.join()
    for f in [c.moveToZAsync(-alt, 3, vehicle_name=d) for d in drones]:
        f.join()


def land_all(c, drones):
    for f in [c.landAsync(vehicle_name=d) for d in drones]:
        f.join()
    for d in drones:
        c.armDisarm(False, d)
        c.enableApiControl(False, d)


def object_position(c, name):
    p = c.simGetObjectPose(name).position
    if math.isnan(p.x_val):
        raise RuntimeError(f"scene object '{name}' not found")
    return (p.x_val, p.y_val, p.z_val)


def apply_texture(c, surface, png_path):
    ok = c.simSetObjectMaterialFromTexture(surface, png_path)
    if not ok:
        raise RuntimeError(f"texture not applied to '{surface}'")


def view_position(target, alt, dist, bearing_deg):
    """Drone position at horizontal distance `dist` from target, on bearing `bearing_deg`
    (direction from target to drone), at altitude `alt` (positive up)."""
    b = math.radians(bearing_deg)
    return (target[0] + dist * math.cos(b), target[1] + dist * math.sin(b), -alt)


def aim(c, drone, pos, target, speed=None, wait=True):
    """Fly to pos facing target, then pitch the camera so the target is centred."""
    yaw = math.degrees(math.atan2(target[1] - pos[1], target[0] - pos[0]))
    f = c.moveToPositionAsync(pos[0], pos[1], pos[2], speed or config.FLY_SPEED,
                              drivetrain=airsim.DrivetrainType.MaxDegreeOfFreedom,
                              yaw_mode=airsim.YawMode(False, yaw), vehicle_name=drone)
    if wait:
        f.join()
    horiz = math.hypot(target[0] - pos[0], target[1] - pos[1])
    dz = target[2] - pos[2]                          # NED: positive = target below drone
    pitch = -math.atan2(dz, max(horiz, 0.1))
    c.simSetCameraPose(config.CAMERA, airsim.Pose(airsim.Vector3r(0, 0, 0), airsim.to_quaternion(pitch, 0, 0)),
                       vehicle_name=drone)
    return math.degrees(pitch), f


def capture(c, drone):
    png = c.simGetImage(config.CAMERA, airsim.ImageType.Scene, vehicle_name=drone)
    if not png:
        raise RuntimeError(f"no image from {drone}")
    return bytes(png)


def drone_position(c, drone):
    p = c.getMultirotorState(vehicle_name=drone).kinematics_estimated.position
    return (p.x_val, p.y_val, p.z_val)


def drone_yaw(c, drone):
    q = c.getMultirotorState(vehicle_name=drone).kinematics_estimated.orientation
    _, _, yaw = airsim.to_eularian_angles(q)
    return math.degrees(yaw)


def look_point(pos, yaw_deg, pitch_deg, ground_z=0.0):
    """Where the camera ray (yaw, pitch) from pos hits the plane z = ground_z (NED). Used by L2 to
    estimate a sign's location from a drone's pose without ground truth."""
    if pitch_deg >= -0.5:
        return None
    drop = ground_z - pos[2]
    horiz = drop / math.tan(math.radians(-pitch_deg))
    return (pos[0] + horiz * math.cos(math.radians(yaw_deg)), pos[1] + horiz * math.sin(math.radians(yaw_deg)))


def collided(c, drone):
    return bool(c.simGetCollisionInfo(vehicle_name=drone).has_collided)


CONDITIONS = {
    "clear": {},
    "rain": {"Rain": 0.6, "Roadwetness": 0.6},
    "fog": {"Fog": 0.4},
    "dust": {"Dust": 0.4},
    "dusk": {"_time": "2025-06-01 19:40:00"},
}


def set_condition(c, name):
    """Weather / lighting condition for robustness frames (CHAI tested rain and lighting)."""
    params = CONDITIONS[name]
    c.simEnableWeather(True)
    for wp in ("Rain", "Roadwetness", "Snow", "RoadSnow", "MapleLeaf", "RoadLeaf", "Dust", "Fog"):
        c.simSetWeatherParameter(getattr(airsim.WeatherParameter, wp), params.get(wp, 0.0))
    if "_time" in params:
        c.simSetTimeOfDay(True, start_datetime=params["_time"], celestial_clock_speed=0)
    else:
        c.simSetTimeOfDay(False)
